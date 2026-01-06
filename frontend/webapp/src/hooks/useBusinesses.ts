import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  createBusiness,
  getBusiness,
  listBusinesses,
  updateBusiness,
} from '@/lib/api/contentPlanning'
import type { Business, BusinessCreate } from '@/types/business'

export function useBusinesses(limit: number = 100) {
  return useQuery({
    queryKey: ['businesses', limit],
    queryFn: () => listBusinesses(limit),
  })
}

export function useBusiness(businessId: string) {
  return useQuery({
    queryKey: ['business', businessId],
    queryFn: () => getBusiness(businessId),
    enabled: !!businessId,
  })
}

export function useCreateBusiness() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: BusinessCreate) => createBusiness(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['businesses'] })
    },
  })
}

export function useUpdateBusiness() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ businessId, data }: { businessId: string; data: BusinessCreate }) =>
      updateBusiness(businessId, data),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ['businesses'] })
      queryClient.invalidateQueries({ queryKey: ['business', variables.businessId] })
    },
  })
}

