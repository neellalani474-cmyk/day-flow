import React from 'react';
import Layout from '../components/Layout';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';

const Employees = () => {
  return (
    <Layout>
      <div className="space-y-6" data-testid="employees-page">
        <h1 className="text-4xl font-bold tracking-tight">Employee Management</h1>
        <Card>
          <CardHeader>
            <CardTitle>All Employees</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-muted-foreground">Employee list and management coming soon...</p>
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
};

export default Employees;
