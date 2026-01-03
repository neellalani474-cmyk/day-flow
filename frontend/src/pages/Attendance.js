import React from 'react';
import Layout from '../components/Layout';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import api from '../utils/api';
import { toast } from 'sonner';

const Attendance = () => {
  const handleCheckIn = async () => {
    try {
      await api.post('/attendance/check-in');
      toast.success('Checked in successfully');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Check-in failed');
    }
  };

  const handleCheckOut = async () => {
    try {
      await api.post('/attendance/check-out');
      toast.success('Checked out successfully');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Check-out failed');
    }
  };

  return (
    <Layout>
      <div className="space-y-6" data-testid="attendance-page">
        <h1 className="text-4xl font-bold tracking-tight">Attendance</h1>
        <Card>
          <CardHeader>
            <CardTitle>Mark Attendance</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex space-x-4">
              <Button onClick={handleCheckIn} data-testid="check-in-button">Check In</Button>
              <Button onClick={handleCheckOut} variant="outline" data-testid="check-out-button">
                Check Out
              </Button>
            </div>
            <p className="text-sm text-muted-foreground">Full attendance history coming soon...</p>
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
};

export default Attendance;
