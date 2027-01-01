// Made by scripts/hit_type.py out of src/crolab/contracts.py.
export interface Hit {
  id: string;
  name: 'page_viewed' | 'collection_viewed' | 'product_viewed' | 'product_added_to_cart' | 'cart_viewed' | 'checkout_started' | 'checkout_contact_info_submitted' | 'checkout_address_info_submitted' | 'checkout_shipping_info_submitted' | 'payment_info_submitted' | 'checkout_completed' | 'trial_seen';
  at: string;
  visitor: string;
  device: 'phone' | 'tablet' | 'computer';
  path: string;
  referrer?: string | null;
  utm_source?: string | null;
  utm_medium?: string | null;
  utm_campaign?: string | null;
  product?: string | null;
  variant?: string | null;
  quantity?: number | null;
  amount?: number | string | null;
  currency?: string | null;
  checkout?: string | null;
  country?: string | null;
  trial?: string | null;
  version?: 'control' | 'treatment' | null;
}
