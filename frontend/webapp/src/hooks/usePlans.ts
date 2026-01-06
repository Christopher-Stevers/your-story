import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  generatePlan,
  getPlan,
  listPlans,
  approvePlan,
} from '@/lib/api/contentPlanning'
import type { Plan, PlanRequest } from '@/types/plan'

export function usePlans(status?: string, limit: number = 100) {
  return useQuery({
    queryKey: ['plans', status, limit],
    queryFn: () => listPlans(status, limit),
  })
}

export function usePlan(planId: string) {
  return useQuery({
    queryKey: ['plan', planId],
    queryFn: () => getPlan(planId),
    enabled: !!planId,
  })
}

export function useGeneratePlan() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (request: PlanRequest) => generatePlan(request),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['plans'] })
      queryClient.setQueryData(['plan', data.plan_id], data)
    },
  })
}

export function useApprovePlan() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (planId: string) => approvePlan(planId),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['plans'] })
      queryClient.setQueryData(['plan', data.plan_id], data)
    },
  })
}

