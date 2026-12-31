import React, { useState, useLayoutEffect } from 'react';
import axios from 'axios';
import { AuthContext, useAuth } from './authContext';
import { BrowserRouter as Router, Routes, Route, Navigate, Outlet } from 'react-router-dom';
import AuthForm from './components/AuthForm.jsx';

// Defer the calendar, charts and protected pages until a staff route needs them.
const DashboardLayout = React.lazy(() => import('./components/DashboardLayout.jsx'));
const HODHome = React.lazy(() => import('./components/HODHome.jsx'));
const Appointments = React.lazy(() => import('./components/Appointments.jsx'));
const HODHistory = React.lazy(() => import('./components/HODHistory.jsx'));
const HODStudents = React.lazy(() => import('./components/HODStudents.jsx'));
const ProctorLayout = React.lazy(() => import('./components/ProctorLayout.jsx'));
const ProctorProfile = React.lazy(() => import('./components/ProctorProfile.jsx'));
const ProctorSettings = React.lazy(() => import('./components/ProctorSettings.jsx'));
const ProctorDashboard = React.lazy(() => import('./components/ProctorDashboard.jsx'));
const ProctorStudents = React.lazy(() => import('./components/ProctorStudents.jsx'));
const HODProfile = React.lazy(() => import('./components/HODProfile.jsx'));

// --- Authentication Context ---
const AuthProvider = ({ children }) => {
    const [user, setUser] = useState(() => {
        try {
            return JSON.parse(localStorage.getItem('user'));
        } catch {
            return null;
        }
    });
    const [token, setToken] = useState(localStorage.getItem('token') || null);

    const login = (newToken, userData) => {
        // Existing dashboard requests read storage as soon as their routes mount.
        localStorage.setItem('token', newToken);
        localStorage.setItem('user', JSON.stringify(userData));
        setToken(newToken);
        setUser(userData);
    };

    const logout = () => {
        localStorage.removeItem('token');
        localStorage.removeItem('user');
        setToken(null);
        setUser(null);
    };

    useLayoutEffect(() => {
        if (!token) return;
        // The server validates every token. The timer only clears the staff screen on expiry.
        let expires;
        try {
            const body = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
            expires = JSON.parse(atob(body)).exp * 1000;
        } catch {
            logout();
            return;
        }
        if (!Number.isFinite(expires) || expires <= Date.now()) {
            logout();
            return;
        }
        const timeout = window.setTimeout(logout, expires - Date.now());
        const interceptor = axios.interceptors.response.use(undefined, error => {
            if (error.response?.status === 401 &&
                error.config?.headers?.Authorization === `Bearer ${token}` &&
                localStorage.getItem('token') === token) logout();
            return Promise.reject(error);
        });
        const onStorage = event => {
            if (event.key === 'token' && event.newValue !== token) window.location.replace('/');
        };
        window.addEventListener('storage', onStorage);
        return () => {
            window.clearTimeout(timeout);
            axios.interceptors.response.eject(interceptor);
            window.removeEventListener('storage', onStorage);
        };
    }, [token]);

    return (
        <AuthContext.Provider value={{ token, user, login, logout }}>
            {children}
        </AuthContext.Provider>
    );
};

// --- Protected Route ---
const ProtectedRoute = ({ allowedRoles }) => {
    const { token, user } = useAuth();

    if (!token || !user) return <Navigate to="/" replace />;
    if (allowedRoles && !allowedRoles.includes(user.role)) {
        return <Navigate to="/" replace />;
    }

    return <Outlet />;
};

// A tab kept open during a deployment may reference a retired chunk.
class PageBoundary extends React.Component {
    state = { failed: false };

    static getDerivedStateFromError() {
        return { failed: true };
    }

    render() {
        if (this.state.failed) {
            return <main role="alert" className="p-8 text-slate-800">
                <p>This page could not load. Check your connection and try again.</p>
                <button className="mt-4 underline" onClick={() => window.location.reload()}>Reload page</button>
            </main>;
        }
        return this.props.children;
    }
}

// --- Main App ---
const App = () => (
    <Router>
        <AuthProvider>
            <PageBoundary>
                <React.Suspense fallback={<p role="status" className="p-8">Loading dashboard…</p>}>
                    <Routes>
                        {/* Public */}
                        <Route path="/" element={<AuthForm />} />

                        {/* HOD Protected */}
                        <Route element={<ProtectedRoute allowedRoles={['HOD']} />}>
                            <Route
                                path="/hod/dashboard"
                                element={
                                    <DashboardLayout>
                                        <HODHome />
                                    </DashboardLayout>
                                }
                            />
                            <Route
                                path="/hod/appointments"
                                element={
                                    <DashboardLayout>
                                        <Appointments />
                                    </DashboardLayout>
                                }
                            />
                            <Route
                                path="/hod/students"
                                element={
                                    <DashboardLayout>
                                        <HODStudents />
                                    </DashboardLayout>
                                }
                            />
                            <Route
                                path="/hod/history"
                                element={
                                    <DashboardLayout>
                                        <HODHistory />
                                    </DashboardLayout>
                                }
                            />
                            <Route path="/hod/profile" element={<DashboardLayout><HODProfile /></DashboardLayout>} />
                        </Route>

                        {/* Proctor Protected */}
                        <Route element={<ProtectedRoute allowedRoles={['Proctor']} />}>
                            <Route
                                path="/proctor/dashboard"
                                element={
                                    <ProctorLayout>
                                        <ProctorDashboard />
                                    </ProctorLayout>
                                }
                            />
                            <Route
                                path="/proctor/students"
                                element={
                                    <ProctorLayout>
                                        <ProctorStudents />
                                    </ProctorLayout>
                                }
                            />
                            <Route
                                path="/proctor/reports"
                                element={
                                    <ProctorLayout>
                                        <ProctorStudents reports />
                                    </ProctorLayout>
                                }
                            />
                            <Route
                                path="/proctor/profile"
                                element={
                                    <ProctorLayout>
                                        <ProctorProfile />
                                    </ProctorLayout>
                                }
                            />
                            <Route
                                path="/proctor/settings"
                                element={
                                    <ProctorLayout>
                                        <ProctorSettings />
                                    </ProctorLayout>
                                }
                            />
                        </Route>

                        {/* Fallback */}
                        <Route path="*" element={<Navigate to="/" replace />} />
                    </Routes>
                </React.Suspense>
            </PageBoundary>
        </AuthProvider>
    </Router>
);

export default App;
