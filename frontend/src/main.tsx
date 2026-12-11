import { useEffect } from "react"
import { createRoot } from "react-dom/client"
import { BrowserRouter, Route, Routes, useLocation } from "react-router-dom"
import { AccountSettings, AuthPage, ProfilePage } from "./features/auth/pages"
import { RequireRole, SessionProvider } from "./features/auth/session"
import { NotFound } from "./features/extensions/pages"
import { MarketAdminDetail, MarketAdminList, MarketEditor, SessionAdmin } from "./features/markets/admin"
import { Home, MarketPublicDetail, MarketSearch } from "./features/markets/public"
import { CustomerOrders } from "./features/orders/customer"
import { VendorInventory, VendorOrders } from "./features/orders/vendor"
import { Operations, StaffAssignments, VendorAnalytics } from "./features/operations/pages"
import { OrganizerHome } from "./features/organizer/home"
import { UserAdmin } from "./features/organizer/users"
import { OrganizerVendors } from "./features/vendor-booth/organizer"
import { VendorDirectory, VendorPublicDetail } from "./features/vendor-booth/public"
import { VendorApplications, VendorAssignments, VendorHome, VendorProducts } from "./features/vendor-booth/vendor"
import { VenueAdminDetail, VenueAdminList, VenueEditor } from "./features/venues/admin"
import { PublicLayout, WorkspaceLayout } from "./shared/layout"
import { ToastProvider } from "./shared/ui"
import "./style.css"

function AppRoutes() {
  const { pathname } = useLocation()
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])
  return <Routes>
    <Route element={<PublicLayout/>}>
      <Route index element={<Home/>}/>
      <Route path="markets" element={<MarketSearch/>}/>
      <Route path="markets/:marketId" element={<MarketPublicDetail/>}/>
      <Route path="vendors" element={<VendorDirectory/>}/>
      <Route path="vendors/:vendorId" element={<VendorPublicDetail/>}/>
      <Route path="login" element={<AuthPage key="login"/>}/>
      <Route path="register" element={<AuthPage key="register" register/>}/>
      <Route path="*" element={<NotFound/>}/>
    </Route>
    <Route path="account" element={<RequireRole><WorkspaceLayout role="Customer"/></RequireRole>}>
      <Route index element={<ProfilePage/>}/>
      <Route path="settings" element={<AccountSettings/>}/>
      <Route path="orders" element={<CustomerOrders/>}/>
    </Route>
    <Route path="organizer" element={<RequireRole role="Organizer"><WorkspaceLayout role="Organizer"/></RequireRole>}>
      <Route index element={<OrganizerHome/>}/>
      <Route path="venues" element={<VenueAdminList/>}/>
      <Route path="venues/new" element={<VenueEditor/>}/>
      <Route path="venues/:venueId" element={<VenueAdminDetail/>}/>
      <Route path="venues/:venueId/edit" element={<VenueEditor/>}/>
      <Route path="markets" element={<MarketAdminList/>}/>
      <Route path="markets/new" element={<MarketEditor/>}/>
      <Route path="markets/:marketId" element={<MarketAdminDetail/>}/>
      <Route path="markets/:marketId/edit" element={<MarketEditor/>}/>
      <Route path="markets/:marketId/sessions" element={<SessionAdmin/>}/>
      <Route path="users" element={<UserAdmin/>}/>
      <Route path="vendors" element={<OrganizerVendors/>}/>
      <Route path="operations" element={<Operations/>}/>
    </Route>
    <Route path="vendor" element={<RequireRole role="Vendor"><WorkspaceLayout role="Vendor"/></RequireRole>}>
      <Route index element={<VendorHome/>}/>
      <Route path="analytics" element={<VendorAnalytics/>}/>
      <Route path="products" element={<VendorProducts/>}/>
      <Route path="applications" element={<VendorApplications/>}/>
      <Route path="assignments" element={<VendorAssignments/>}/>
      <Route path="inventory" element={<VendorInventory/>}/>
      <Route path="orders" element={<VendorOrders/>}/>
    </Route>
    <Route path="staff" element={<RequireRole role="Staff"><WorkspaceLayout role="Staff"/></RequireRole>}>
      <Route index element={<StaffAssignments/>}/>
      <Route path="assignments" element={<StaffAssignments/>}/>
    </Route>
  </Routes>
}

const root = document.getElementById("root")
if (!root) throw new Error("Missing application root")
createRoot(root).render(<BrowserRouter><SessionProvider><ToastProvider><AppRoutes/></ToastProvider></SessionProvider></BrowserRouter>)
