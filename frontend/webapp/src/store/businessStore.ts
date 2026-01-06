import { create } from 'zustand'
import type { Business } from '@/types/business'

interface BusinessStore {
  selectedBusinessId: string | null
  setSelectedBusinessId: (id: string | null) => void
  businesses: Business[]
  setBusinesses: (businesses: Business[]) => void
}

export const useBusinessStore = create<BusinessStore>((set) => ({
  selectedBusinessId: null,
  setSelectedBusinessId: (id) => set({ selectedBusinessId: id }),
  businesses: [],
  setBusinesses: (businesses) => set({ businesses }),
}))

