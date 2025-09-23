# CloudCapital Widget

A macOS widget application built with React + TypeScript + Vite + Tauri v1 for monitoring cloud spending.

## Features

- **Transparent Window**: No decorations, draggable region, always-on-top toggle
- **System Tray**: Hide/show from tray, minimize to tray functionality
- **Cognito Authentication**: PKCE flow with loopback callback on `http://localhost:5317/callback`
- **macOS Keychain**: Secure storage of refresh tokens
- **Three Tabs**: Basic (default), Monthly, Daily with entitlement prompts
- **BFF Integration**: Calls to `/me`, `/overview/basic`, `/monthly/*`, `/daily/*`, `/notifications/budgets`
- **Metadata Display**: Shows "Last refresh" and "Data through" information

## Prerequisites

- Node.js 18+ and pnpm
- Rust and Cargo
- macOS (for Keychain integration)

## Setup

1. Install dependencies:

   ```bash
   pnpm install
   ```

2. Configure Cognito:

   - Update `CLIENT_ID` in `src-tauri/src/auth.rs`
   - Update `COGNITO_DOMAIN` if using a different domain
   - Update `BFF_BASE_URL` in `src-tauri/src/api.rs` for your BFF endpoint

3. Development:

   ```bash
   pnpm tauri:dev
   ```

4. Build:
   ```bash
   pnpm tauri:build
   ```

## Architecture

### Frontend (React + TypeScript + Vite)

- `src/App.tsx` - Main application component with tab navigation
- `src/components/` - React components for each tab and UI elements
- `src/contexts/AuthContext.tsx` - Authentication state management
- `src/types/index.ts` - TypeScript type definitions

### Backend (Rust + Tauri)

- `src-tauri/src/main.rs` - Tauri app setup with system tray
- `src-tauri/src/auth.rs` - Cognito authentication with PKCE
- `src-tauri/src/api.rs` - BFF API integration
- `src-tauri/src/keychain.rs` - macOS Keychain integration
- `src-tauri/src/ui.rs` - UI-related Tauri commands

## Configuration

### Tauri Configuration (`tauri.conf.json`)

- Transparent window with no decorations
- Fixed size (400x600)
- System tray integration
- HTTP allowlist for localhost and AWS services

### Authentication Flow

1. User clicks "Sign In"
2. PKCE parameters generated
3. Browser opens to Cognito Hosted UI
4. User authenticates
5. Callback received on `localhost:5317`
6. Authorization code exchanged for tokens
7. Tokens stored in macOS Keychain

## API Endpoints

The widget calls these BFF endpoints:

- `GET /me` - User information
- `GET /overview/basic` - Basic spending overview
- `GET /monthly` - Monthly spending data
- `GET /daily` - Daily spending data
- `GET /notifications/budgets` - Budget notifications
- `GET /entitlements/monthly` - Monthly data entitlement
- `GET /entitlements/daily` - Daily data entitlement
- `POST /refresh` - Trigger data refresh

## Development Notes

- The app uses a transparent window with custom styling
- System tray provides hide/show functionality
- Always-on-top can be toggled via the pin button
- Entitlement checks show upgrade prompts for premium features
- All API calls are authenticated using stored tokens
- Refresh tokens are automatically renewed when expired

## Bundle Information

- **Bundle ID**: `com.cloudcapital.widget`
- **Product Name**: `CloudCapital`
- **Version**: `0.1.0`
- **Target**: macOS 10.13+









