'use client'

import Link from 'next/link'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Building2, ArrowRight } from 'lucide-react'
import type { Business } from '@/types/business'

interface BusinessCardProps {
  business: Business
}

export function BusinessCard({ business }: BusinessCardProps) {
  return (
    <Card className="hover:shadow-lg transition-shadow">
      <CardHeader>
        <div className="flex items-start justify-between">
          <div className="flex items-center space-x-2">
            <Building2 className="h-5 w-5 text-primary-500" />
            <CardTitle className="text-lg">{business.business_name}</CardTitle>
          </div>
          {business.business_type && (
            <Badge variant="secondary">{business.business_type}</Badge>
          )}
        </div>
        <CardDescription className="line-clamp-2 mt-2">
          {business.description}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="flex items-center justify-between">
          <div className="flex flex-wrap gap-2">
            {business.brand_values.slice(0, 3).map((value) => (
              <Badge key={value} variant="outline" className="text-xs">
                {value}
              </Badge>
            ))}
          </div>
          <Link href={`/businesses/${business.business_id}`}>
            <Button variant="ghost" size="sm">
              View
              <ArrowRight className="ml-2 h-4 w-4" />
            </Button>
          </Link>
        </div>
      </CardContent>
    </Card>
  )
}

