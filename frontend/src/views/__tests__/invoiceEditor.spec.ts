import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { settleConfirm } from '@/utils/confirm'

import InvoiceEditorView from '../InvoiceEditorView.vue'

const stamp = '2026-11-19T06:00:00Z'

const item = {
  id: 100,
  piece: 10,
  service: 5,
  service_name: 'ألواح',
  service_color: '#3b82f6',
  cost_method: 'quantity',
  unit_price: '25.00',
  quantity: '2.000',
  length: null,
  width: null,
  measure: null,
  discount_amount: '0.00',
  line_subtotal: '50.00',
  line_total: '50.00',
  position: 1,
  created_at: stamp,
  updated_at: stamp,
}

function makeInvoice(overrides: Record<string, unknown> = {}) {
  return {
    id: 1,
    number: 'INV-2026-00001',
    client: 1,
    client_name: 'Ali',
    issue_date: '2026-11-19',
    status: 'confirmed',
    discount_amount: '0.00',
    notes: '',
    subtotal: '50.00',
    rounding_adjustment: '0.00',
    total: '50.00',
    amount_paid: '0.00',
    amount_remaining: '50.00',
    payment_status: 'unpaid',
    is_settled: false,
    confirmed_at: stamp,
    cancelled_at: null,
    printed_at: null,
    pieces: [
      {
        id: 10,
        length: '300.000',
        width: '200.000',
        quantity: 1,
        notes: '',
        piece_subtotal: '50.00',
        piece_total: '50.00',
        position: 1,
        items: [item],
        created_at: stamp,
        updated_at: stamp,
      },
    ],
    items: [item],
    created_at: stamp,
    updated_at: stamp,
    deleted_at: null,
    created_by: 1,
    updated_by: 1,
    ...overrides,
  }
}

const statement = {
  client: { id: 1, name: 'Ali', phone: '0100', email: '', address: '', note: '' },
  total_charged: '50.00',
  total_deposits: '0.00',
  total_expenses: '0.00',
  balance_due: '50.00',
  invoices: [],
  deposits: [],
}

interface Call {
  url: string
  method: string
  body: string | null
}

let calls: Call[] = []

function stubFetch(invoice: Record<string, unknown>) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      calls.push({
        url,
        method: init?.method ?? 'GET',
        body: typeof init?.body === 'string' ? init.body : null,
      })
      let body: unknown = { count: 0, next: null, previous: null, results: [] }
      if (url.includes('/statement/')) body = statement
      else if (/\/invoices\/1\//.test(url)) body = invoice
      return new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      })
    }),
  )
}

async function mountEditor(invoice: Record<string, unknown>) {
  stubFetch(invoice)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/:pathMatch(.*)*', component: InvoiceEditorView }],
  })
  router.push('/invoices/1')
  await router.isReady()
  const wrapper = mount(InvoiceEditorView, {
    props: { id: '1' },
    global: { plugins: [createPinia(), router] },
  })
  await flushPromises()
  return wrapper
}

function normalized(text: string) {
  return text.replace(/\s+/g, ' ')
}

function buttonWith(wrapper: ReturnType<typeof mount>, label: string) {
  return wrapper
    .findAll('button')
    .find((button) => normalized(button.text()).includes(label))
}

describe('invoice editor — changing a confirmed invoice', () => {
  beforeEach(() => {
    calls = []
    setActivePinia(createPinia())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('offers adding and editing on a confirmed invoice that is not printed', async () => {
    const wrapper = await mountEditor(makeInvoice())
    const text = normalized(wrapper.text())

    expect(text).toContain('وتعديلها حتى طباعتها')
    expect(text).toContain('إضافة قطعة / خدمة')
    expect(buttonWith(wrapper, 'إضافة خدمة لهذه القطعة')).toBeDefined()
    expect(buttonWith(wrapper, 'تعديل القطعة')).toBeDefined()
    expect(buttonWith(wrapper, 'حذف القطعة')).toBeDefined()
    expect(buttonWith(wrapper, 'تعديل')).toBeDefined()
  })

  it('keeps the header locked even while pieces stay editable', async () => {
    const wrapper = await mountEditor(makeInvoice())

    expect(wrapper.find('input[type="date"]').attributes('disabled')).toBeDefined()
    expect(buttonWith(wrapper, 'حفظ الرأس')).toBeUndefined()
  })

  it('freezes pieces and services once the invoice is printed', async () => {
    const wrapper = await mountEditor(makeInvoice({ printed_at: stamp }))
    const text = normalized(wrapper.text())

    expect(text).toContain('تمت طباعة الفاتورة — لا يمكن إضافة أو تعديل أو حذف القطع والخدمات.')
    expect(text).not.toContain('إضافة قطعة / خدمة')
    expect(buttonWith(wrapper, 'إضافة خدمة لهذه القطعة')).toBeUndefined()
    expect(buttonWith(wrapper, 'تعديل القطعة')).toBeUndefined()
    expect(buttonWith(wrapper, 'حذف القطعة')).toBeUndefined()
  })

  it('patches the service after the confirmed-invoice prompt is accepted', async () => {
    const wrapper = await mountEditor(makeInvoice())

    await buttonWith(wrapper, 'تعديل')!.trigger('click')
    await flushPromises()
    expect(normalized(wrapper.text())).toContain('تعديل الخدمة: ألواح')

    await buttonWith(wrapper, 'حفظ التعديل')!.trigger('click')
    await flushPromises()
    // Nothing is sent until the "confirmed invoice" prompt is accepted.
    expect(calls.some((call) => call.method === 'PATCH')).toBe(false)

    settleConfirm(true)
    await flushPromises()

    const patch = calls.find((call) => call.method === 'PATCH')
    expect(patch?.url).toContain('/api/v1/invoices/1/items/100/')
    expect(JSON.parse(patch!.body!)).toMatchObject({ unit_price: '25.00' })
  })

  it('refuses a fractional عدد القطع and sends nothing', async () => {
    const wrapper = await mountEditor(makeInvoice())

    await buttonWith(wrapper, 'تعديل القطعة')!.trigger('click')
    await flushPromises()

    // length/width step by 0.001; the piece count is the whole-step input.
    const count = wrapper.find('.extra-form input[step="1"]')
    expect(count.exists()).toBe(true)
    await count.setValue('1.5')
    await buttonWith(wrapper, 'حفظ التعديل')!.trigger('click')
    await flushPromises()

    expect(normalized(wrapper.text())).toContain('عدد القطع يجب أن يكون رقمًا صحيحًا')
    expect(calls.some((call) => call.method === 'PATCH')).toBe(false)
  })

  it('sends a whole عدد القطع as a number', async () => {
    const wrapper = await mountEditor(makeInvoice())

    await buttonWith(wrapper, 'تعديل القطعة')!.trigger('click')
    await flushPromises()
    await wrapper.find('.extra-form input[step="1"]').setValue('3')
    await buttonWith(wrapper, 'حفظ التعديل')!.trigger('click')
    await flushPromises()
    settleConfirm(true)
    await flushPromises()

    const patch = calls.find((call) => call.method === 'PATCH')
    expect(patch?.url).toContain('/api/v1/invoices/1/pieces/10/')
    expect(JSON.parse(patch!.body!).quantity).toBe(3)
  })

  it('abandons the edit when the prompt is dismissed', async () => {
    const wrapper = await mountEditor(makeInvoice())

    await buttonWith(wrapper, 'تعديل القطعة')!.trigger('click')
    await flushPromises()
    await buttonWith(wrapper, 'حفظ التعديل')!.trigger('click')
    await flushPromises()

    settleConfirm(false)
    await flushPromises()

    expect(calls.some((call) => call.method === 'PATCH')).toBe(false)
  })
})
