import React from 'react';
import Layout from '../components/Layout';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';

const Payroll = () => {
  return (
    <Layout>
      <div className="space-y-6" data-testid="payroll-page">
        <h1 className="text-4xl font-bold tracking-tight">Payroll</h1>
        <Card>
          <CardHeader>
            <CardTitle>Salary Information</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-muted-foreground">Payroll details and salary slips coming soon...</p>
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
};

export default Payroll;
