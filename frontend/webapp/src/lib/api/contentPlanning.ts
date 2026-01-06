import axios from 'axios'
import type { Business, BusinessCreate } from '@/types/business'
import type { Plan, PlanRequest } from '@/types/plan'
import type { ApiError } from '@/types/api'

const API_URL = process.env.NEXT_PUBLIC_CONTENT_PLANNING_URL || 'http://localhost:5003'

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

export async function createBusiness(data: BusinessCreate): Promise<Business> {
  const response = await api.post<Business>('/businesses', data)
  return response.data
}

export async function getBusiness(businessId: string): Promise<Business> {
  const response = await api.get<Business>(`/businesses/${businessId}`)
  return response.data
}

export async function listBusinesses(limit: number = 100): Promise<Business[]> {
  const response = await api.get<Business[]>('/businesses', {
    params: { limit },
  })
  return response.data
}

export async function updateBusiness(
  businessId: string,
  data: BusinessCreate
): Promise<Business> {
  const response = await api.put<Business>(`/businesses/${businessId}`, data)
  return response.data
}

export async function generatePlan(request: PlanRequest): Promise<Plan> {
  const response = await api.post<Plan>('/plans/generate', request)
  return response.data
}

export async function getPlan(planId: string): Promise<Plan> {
  const response = await api.get<Plan>(`/plans/${planId}`)
  return response.data
}

export async function listPlans(
  status?: string,
  limit: number = 100
): Promise<Plan[]> {
  const response = await api.get<Plan[]>('/plans', {
    params: { status, limit },
  })
  return response.data
}

export async function approvePlan(planId: string): Promise<Plan> {
  const response = await api.post<Plan>(`/plans/${planId}/approve`)
  return response.data
}

