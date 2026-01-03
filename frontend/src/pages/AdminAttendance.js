import React from 'react';
import Layout from '../components/Layout';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';

const AdminAttendance = () => {
  return (
    <Layout>
      <div className="space-y-6" data-testid="admin-attendance-page">
        <h1 className="text-4xl font-bold tracking-tight">Attendance Management</h1>
        <Card>
          <CardHeader>
            <CardTitle>All Attendance Records</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-muted-foreground">Attendance overview and management coming soon...</p>
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
};

export default AdminAttendance;
