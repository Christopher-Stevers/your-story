# Webapp Build Plan

## Overview

Build a modern, responsive webapp using T3 Stack (Next.js, TypeScript, tRPC client) that integrates with the backend services (content-planning, content-indexing, execute-create-clip) to provide a complete video creation workflow.

## Technology Stack

### Core Framework
- **Next.js 14+** (App Router) - React framework with SSR/SSG
- **TypeScript** - Type safety
- **React 18+** - UI library

### Styling & UI
- **Tailwind CSS** - Utility-first CSS framework
- **shadcn/ui** - High-quality component library
- **Framer Motion** - Smooth animations
- **Lucide React** - Modern icon library

### Data Fetching
- **tRPC Client** - Type-safe API client (frontend-only, no tRPC server)
- **TanStack Query (React Query)** - Server state management
- **Zod** - Schema validation

### File Upload
- **react-dropzone** - Drag-and-drop file upload
- **axios** or **fetch** - HTTP client for file uploads

### State Management
- **Zustand** or **Jotai** - Lightweight client state management
- **React Context** - For global app state (selected business, etc.)

## Project Structure

```
frontend/webapp/
├── src/
│   ├── app/                    # Next.js App Router
│   │   ├── layout.tsx          # Root layout
│   │   ├── page.tsx            # Home/dashboard
│   │   ├── businesses/
│   │   │   ├── page.tsx        # Business list
│   │   │   ├── new/
│   │   │   │   └── page.tsx    # Create business
│   │   │   └── [id]/
│   │   │       ├── page.tsx    # Business detail
│   │   │       ├── upload/
│   │   │       │   └── page.tsx # Upload clips
│   │   │       ├── plans/
│   │   │       │   ├── page.tsx # Plans list
│   │   │       │   ├── new/
│   │   │       │   │   └── page.tsx # Generate plan
│   │   │       │   └── [planId]/
│   │   │       │       ├── page.tsx # Plan detail
│   │   │       │       └── execute/
│   │   │       │           └── page.tsx # Execute plan
│   │   │       └── videos/
│   │   │           └── page.tsx # Generated videos
│   │   └── api/                # API routes (if needed for proxying)
│   ├── components/
│   │   ├── ui/                 # shadcn/ui components
│   │   │   ├── button.tsx
│   │   │   ├── card.tsx
│   │   │   ├── input.tsx
│   │   │   ├── dialog.tsx
│   │   │   ├── select.tsx
│   │   │   ├── toast.tsx
│   │   │   └── ...
│   │   ├── business/
│   │   │   ├── BusinessCard.tsx
│   │   │   ├── BusinessForm.tsx
│   │   │   └── BusinessSelector.tsx
│   │   ├── upload/
│   │   │   ├── FileUploadZone.tsx
│   │   │   ├── FileList.tsx
│   │   │   └── UploadProgress.tsx
│   │   ├── plan/
│   │   │   ├── PlanCard.tsx
│   │   │   ├── PlanViewer.tsx
│   │   │   └── PlanGenerator.tsx
│   │   ├── video/
│   │   │   ├── VideoPlayer.tsx
│   │   │   ├── VideoCard.tsx
│   │   │   └── ExecutionStatus.tsx
│   │   └── layout/
│   │       ├── Header.tsx
│   │       ├── Sidebar.tsx
│   │       └── Navigation.tsx
│   ├── lib/
│   │   ├── trpc/               # tRPC client setup
│   │   │   ├── client.ts       # tRPC client instance
│   │   │   └── routers/        # tRPC router definitions (client-side)
│   │   │       ├── contentPlanning.ts
│   │   │       ├── contentIndexing.ts
│   │   │       └── executeCreateClip.ts
│   │   ├── api/                # Direct API clients (for file uploads)
│   │   │   ├── contentPlanning.ts
│   │   │   ├── contentIndexing.ts
│   │   │   └── executeCreateClip.ts
│   │   ├── utils.ts
│   │   └── constants.ts
│   ├── hooks/
│   │   ├── useBusinesses.ts
│   │   ├── usePlans.ts
│   │   ├── useUpload.ts
│   │   └── useVideoExecution.ts
│   ├── store/                  # Zustand stores
│   │   ├── businessStore.ts
│   │   └── uiStore.ts
│   ├── types/                  # TypeScript types
│   │   ├── business.ts
│   │   ├── plan.ts
│   │   └── api.ts
│   └── styles/
│       └── globals.css         # Global styles + Tailwind
├── public/                     # Static assets
├── .env.local                  # Environment variables
├── next.config.js
├── tailwind.config.ts
├── tsconfig.json
└── package.json
```

## Design System

### Color Palette
Based on modern, clean aesthetic similar to polarity.cc:

```typescript
// tailwind.config.ts colors
colors: {
  primary: {
    50: '#f0f4ff',
    100: '#e0e9ff',
    200: '#c7d7fe',
    300: '#a4b8fc',
    400: '#8190f8',
    500: '#667eea',  // Main primary
    600: '#5568d3',
    700: '#4751b0',
    800: '#3d4590',
    900: '#383d75',
  },
  secondary: {
    50: '#faf5ff',
    100: '#f3e8ff',
    200: '#e9d5ff',
    300: '#d8b4fe',
    400: '#c084fc',
    500: '#a855f7',
    600: '#9333ea',
    700: '#7e22ce',
    800: '#6b21a8',
    900: '#581c87',
  },
  neutral: {
    50: '#fafafa',
    100: '#f5f5f5',
    200: '#e5e5e5',
    300: '#d4d4d4',
    400: '#a3a3a3',
    500: '#737373',
    600: '#525252',
    700: '#404040',
    800: '#262626',
    900: '#171717',
  }
}
```

### Typography
- **Headings**: Inter or Geist (modern sans-serif)
- **Body**: Inter or system font stack
- **Code**: JetBrains Mono or Fira Code

### Spacing & Layout
- Consistent spacing scale (4px base unit)
- Max content width: 1280px
- Card border radius: 12px-16px
- Smooth transitions (200-300ms)

## Implementation Phases

### Phase 1: Project Setup & Foundation

#### 1.1 Initialize Next.js Project
```bash
npx create-next-app@latest . --typescript --tailwind --app --no-src-dir=false
```

#### 1.2 Install Dependencies
```bash
# Core
npm install @tanstack/react-query zod

# UI Components
npx shadcn-ui@latest init
npx shadcn-ui@latest add button card input dialog select toast progress badge

# File Upload
npm install react-dropzone

# State Management
npm install zustand

# Animations
npm install framer-motion

# Icons
npm install lucide-react

# HTTP Client (for file uploads)
npm install axios
```

#### 1.3 Environment Configuration
Create `.env.local`:
```env
NEXT_PUBLIC_CONTENT_PLANNING_URL=http://localhost:5003
NEXT_PUBLIC_CONTENT_INDEXING_URL=http://localhost:5001
NEXT_PUBLIC_EXECUTE_CREATE_CLIP_URL=http://localhost:5002
```

#### 1.4 Setup tRPC Client
Create `src/lib/trpc/client.ts`:
```typescript
import { createTRPCProxyClient, httpBatchLink } from '@trpc/client';
import type { AppRouter } from './routers';

export const trpc = createTRPCProxyClient<AppRouter>({
  links: [
    httpBatchLink({
      url: process.env.NEXT_PUBLIC_CONTENT_PLANNING_URL || 'http://localhost:5003',
    }),
  ],
});
```

Note: Since we're using REST APIs, we'll create wrapper functions that use tRPC-like patterns but call REST endpoints directly.

### Phase 2: API Integration Layer

#### 2.1 Create API Client Functions

**Content Planning Service** (`src/lib/api/contentPlanning.ts`):
```typescript
// Functions for:
// - createBusiness()
// - getBusiness(id)
// - listBusinesses()
// - updateBusiness(id, data)
// - generatePlan(businessId, videoAims?)
// - getPlan(planId)
// - listPlans(status?, limit?)
```

**Content Indexing Service** (`src/lib/api/contentIndexing.ts`):
```typescript
// Functions for:
// - uploadFile(file, businessId?)
// - getClips(filters)
```

**Execute Create Clip Service** (`src/lib/api/executeCreateClip.ts`):
```typescript
// Functions for:
// - createClipFromPlan(planId, email)
// - getJobStatus(jobId)
```

#### 2.2 Create React Query Hooks
Wrap API calls in React Query hooks for caching, loading states, and error handling.

### Phase 3: Core UI Components

#### 3.1 Layout Components
- **Header**: Logo, navigation, user menu (if auth added later)
- **Sidebar**: Business selector, navigation menu
- **Navigation**: Breadcrumbs, page navigation

#### 3.2 Business Components
- **BusinessCard**: Display business info with actions
- **BusinessForm**: Create/edit business form with validation
- **BusinessSelector**: Dropdown/select for choosing active business

#### 3.3 Upload Components
- **FileUploadZone**: Drag-and-drop zone with preview
- **FileList**: List of selected files with remove option
- **UploadProgress**: Progress bar and status for uploads

#### 3.4 Plan Components
- **PlanCard**: Display plan summary
- **PlanViewer**: Detailed plan view with JSON structure
- **PlanGenerator**: Form to generate new plan

#### 3.5 Video Components
- **VideoPlayer**: Video playback component
- **VideoCard**: Video thumbnail and metadata
- **ExecutionStatus**: Real-time status updates for video creation

### Phase 4: Pages & Routes

#### 4.1 Dashboard/Home (`/`)
- Overview of all businesses
- Quick stats (total businesses, plans, videos)
- Recent activity feed
- Quick actions (create business, upload files)

#### 4.2 Business Management
- **`/businesses`**: List all businesses
- **`/businesses/new`**: Create new business form
- **`/businesses/[id]`**: Business detail page with tabs:
  - Overview
  - Uploaded Clips
  - Video Plans
  - Generated Videos

#### 4.3 File Upload
- **`/businesses/[id]/upload`**: Upload page with drag-and-drop
  - Multiple file selection
  - ZIP file support
  - Upload progress
  - Success/error feedback

#### 4.4 Plan Management
- **`/businesses/[id]/plans`**: List all plans for business
- **`/businesses/[id]/plans/new`**: Generate new plan
  - Form with video aims input
  - Plan generation status
  - Plan preview after generation
- **`/businesses/[id]/plans/[planId]`**: Plan detail view
  - Plan JSON structure viewer
  - Plan metadata
  - Execute button

#### 4.5 Video Execution
- **`/businesses/[id]/plans/[planId]/execute`**: Execute plan
  - Email input
  - Execution status (polling)
  - Video preview when ready
  - Download link

### Phase 5: State Management

#### 5.1 Zustand Stores
- **businessStore**: Selected business, business list cache
- **uiStore**: Sidebar state, theme, notifications

#### 5.2 React Query Integration
- Cache business data
- Cache plans
- Optimistic updates
- Background refetching

### Phase 6: Polish & Enhancements

#### 6.1 Animations
- Page transitions (Framer Motion)
- Loading states with skeletons
- Smooth hover effects
- Toast notifications

#### 6.2 Error Handling
- Error boundaries
- User-friendly error messages
- Retry mechanisms
- Offline detection

#### 6.3 Performance
- Image optimization
- Code splitting
- Lazy loading
- Optimistic UI updates

#### 6.4 Accessibility
- Keyboard navigation
- ARIA labels
- Focus management
- Screen reader support

## Key Features Implementation

### 1. Business Creation Flow
```
User fills form → Submit → API call → Success toast → Redirect to business detail
```

### 2. File Upload Flow
```
Select files → Preview list → Select business → Upload → Progress tracking → Success/Error
```

### 3. Plan Generation Flow
```
Select business → Enter video aims → Generate → Loading state → Display plan → Option to execute
```

### 4. Video Execution Flow
```
Select plan → Enter email → Execute → Poll status → Display video when ready
```

## API Integration Details

### Content Planning Service
- Base URL: `http://localhost:5003`
- Endpoints:
  - `POST /businesses` - Create business
  - `GET /businesses` - List businesses
  - `GET /businesses/{id}` - Get business
  - `PUT /businesses/{id}` - Update business
  - `POST /plans/generate` - Generate plan
  - `GET /plans/{id}` - Get plan
  - `GET /plans` - List plans

### Content Indexing Service
- Base URL: `http://localhost:5001`
- Endpoints:
  - `POST /upload?business_id={id}` - Upload file
  - `GET /clips?business_id={id}` - Get clips

### Execute Create Clip Service
- Base URL: `http://localhost:5002`
- Endpoints:
  - `POST /api/create-clip-from-plan` - Execute plan
  - `GET /api/status/{job_id}` - Get job status

## Styling Guidelines

### Modern Design Principles
1. **Clean & Minimal**: Lots of white space, clear hierarchy
2. **Smooth Animations**: Subtle transitions, not jarring
3. **Consistent Spacing**: Use Tailwind spacing scale
4. **Card-based Layout**: Information grouped in cards
5. **Gradient Accents**: Subtle gradients for visual interest
6. **Glass Morphism**: Subtle backdrop blur effects where appropriate

### Component Styling Examples
- **Cards**: White background, subtle shadow, rounded corners
- **Buttons**: Gradient backgrounds, smooth hover effects
- **Inputs**: Clean borders, focus states with primary color
- **Modals**: Backdrop blur, centered, smooth animations

## Testing Strategy

### Unit Tests
- Component rendering
- Form validation
- API client functions

### Integration Tests
- User flows (create business → upload → plan → execute)
- API integration
- Error handling

### E2E Tests (Optional)
- Playwright or Cypress for critical user journeys

## Deployment Considerations

### Build Configuration
- Next.js static export (if needed)
- Environment variable management
- API proxy configuration (CORS handling)

### Performance
- Image optimization
- Code splitting
- Bundle size optimization

## Future Enhancements

1. **Authentication**: User accounts and multi-tenancy
2. **Real-time Updates**: WebSocket integration for job status
3. **Video Preview**: In-app video player
4. **Analytics**: Track usage and performance
5. **Content Sharpening**: Integration when API is ready
6. **Advanced Filtering**: Search and filter businesses, plans, videos
7. **Bulk Operations**: Batch upload, batch plan generation

## Success Criteria

1. ✅ User can create a business
2. ✅ User can upload files for a business
3. ✅ User can generate a video plan
4. ✅ User can execute a plan to create a video
5. ✅ UI is modern, responsive, and polished
6. ✅ All API integrations work correctly
7. ✅ Error handling is user-friendly
8. ✅ Loading states provide good UX

## Timeline Estimate

- **Phase 1-2**: 2-3 days (Setup + API layer)
- **Phase 3**: 3-4 days (Core components)
- **Phase 4**: 4-5 days (Pages & routes)
- **Phase 5-6**: 2-3 days (State + Polish)
- **Total**: ~11-15 days for full implementation

