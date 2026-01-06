'use client'

import { useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import { MainLayout } from '@/components/layout/MainLayout'
import { Navigation } from '@/components/layout/Navigation'
import { FileUploadZone } from '@/components/upload/FileUploadZone'
import { UploadProgress } from '@/components/upload/UploadProgress'
import { useUploadFiles } from '@/hooks/useUpload'
import { useBusiness } from '@/hooks/useBusinesses'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { CheckCircle2, Loader2 } from 'lucide-react'
import Link from 'next/link'

export default function UploadPage() {
  const params = useParams()
  const router = useRouter()
  const businessId = params.id as string
  const { data: business } = useBusiness(businessId)
  const uploadFiles = useUploadFiles()

  const [selectedFiles, setSelectedFiles] = useState<File[]>([])
  const [uploadProgress, setUploadProgress] = useState(0)
  const [uploadStatus, setUploadStatus] = useState<'idle' | 'uploading' | 'success' | 'error'>('idle')
  const [uploadMessage, setUploadMessage] = useState<string>('')

  const handleFilesSelected = (files: File[]) => {
    setSelectedFiles(files)
  }

  const handleUpload = async () => {
    if (selectedFiles.length === 0) return

    setUploadStatus('uploading')
    setUploadProgress(0)

    try {
      await uploadFiles.mutateAsync({
        files: selectedFiles,
        businessId,
        onUploadProgress: (progressEvent) => {
          if (progressEvent.total) {
            const percentCompleted = Math.round(
              (progressEvent.loaded * 100) / progressEvent.total
            )
            setUploadProgress(percentCompleted)
          }
        },
      })

      setUploadStatus('success')
      setUploadMessage('Files uploaded successfully!')
      setSelectedFiles([])
      
      // Redirect after a short delay
      setTimeout(() => {
        router.push(`/businesses/${businessId}`)
      }, 2000)
    } catch (error) {
      setUploadStatus('error')
      setUploadMessage('Upload failed. Please try again.')
      console.error('Upload error:', error)
    }
  }

  return (
    <MainLayout>
      <Navigation
        items={[
          { label: 'Businesses', href: '/businesses' },
          { label: business?.business_name || 'Business', href: `/businesses/${businessId}` },
          { label: 'Upload' },
        ]}
      />
      <div className="max-w-3xl mx-auto space-y-6">
        <div>
          <h1 className="text-3xl font-bold">Upload Clips</h1>
          <p className="text-muted-foreground mt-1">
            Upload video, image, or ZIP files for {business?.business_name}
          </p>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Select Files</CardTitle>
            <CardDescription>
              Drag and drop files or click to browse. Supports video, image, and ZIP files.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <FileUploadZone
              onFilesSelected={handleFilesSelected}
              disabled={uploadStatus === 'uploading'}
            />

            {uploadStatus !== 'idle' && (
              <UploadProgress
                progress={uploadProgress}
                status={uploadStatus}
                message={uploadMessage}
              />
            )}

            <div className="flex justify-end space-x-2">
              <Link href={`/businesses/${businessId}`}>
                <Button variant="outline" disabled={uploadStatus === 'uploading'}>
                  Cancel
                </Button>
              </Link>
              <Button
                onClick={handleUpload}
                disabled={selectedFiles.length === 0 || uploadStatus === 'uploading'}
              >
                {uploadStatus === 'uploading' ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Uploading...
                  </>
                ) : uploadStatus === 'success' ? (
                  <>
                    <CheckCircle2 className="mr-2 h-4 w-4" />
                    Success!
                  </>
                ) : (
                  'Upload Files'
                )}
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </MainLayout>
  )
}

