import React from 'react';
import Layout from '../components/Layout';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';

const AdminLeaves = () => {
  return (
    <Layout>
      <div className="space-y-6" data-testid="admin-leaves-page">
        <h1 className="text-4xl font-bold tracking-tight">Leave Management</h1>
        <Card>
          <CardHeader>
            <CardTitle>Leave Approvals</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-muted-foreground">Leave approval interface coming soon...</p>
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
};

export default AdminLeaves;
