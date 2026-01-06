export interface Business {
  business_id: string
  business_name: string
  business_type: string | null
  description: string
  target_audience: string | null
  key_products_services: string[]
  brand_values: string[]
  video_aims: string | null
  created_at?: string
  updated_at?: string
}

export interface BusinessCreate {
  business_name: string
  description: string
  business_type?: string | null
  target_audience?: string | null
  key_products_services?: string[] | null
  brand_values?: string[] | null
  video_aims?: string | null
}

