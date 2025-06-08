import requests
import unittest
import json
from datetime import datetime, timedelta

class ChurchManagementSystemTest(unittest.TestCase):
    def setUp(self):
        self.base_url = "https://59f5ae06-4da3-41b7-819a-b93cec518d11.preview.emergentagent.com/api"
        self.admin_credentials = {
            "email": "admin@church.com",
            "password": "admin123"
        }
        self.token = None
        self.user_id = None
        self.event_id = None
        
        # Login and get token
        self.login()
    
    def login(self):
        """Login and get authentication token"""
        response = requests.post(f"{self.base_url}/auth/login", json=self.admin_credentials)
        self.assertEqual(response.status_code, 200, f"Login failed: {response.text}")
        data = response.json()
        self.token = data["access_token"]
        self.user_id = data["user"]["id"]
        print(f"✅ Login successful as {data['user']['email']} with role {data['user']['role']}")
        return data["user"]
    
    def get_headers(self):
        """Get headers with authentication token"""
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }
    
    def test_01_get_dashboard_stats(self):
        """Test getting dashboard statistics"""
        response = requests.get(f"{self.base_url}/dashboard/stats", headers=self.get_headers())
        self.assertEqual(response.status_code, 200, f"Failed to get dashboard stats: {response.text}")
        data = response.json()
        self.assertIn("total_events", data)
        self.assertIn("total_users", data)
        self.assertIn("total_registrations", data)
        self.assertIn("upcoming_events", data)
        print(f"✅ Dashboard stats retrieved successfully: {data}")
    
    def test_02_create_event(self):
        """Test creating a new event"""
        event_data = {
            "title": f"Test Event {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "description": "This is a test event created by automated testing",
            "date_time": (datetime.now() + timedelta(days=7)).isoformat(),
            "location": "Test Location",
            "max_participants": 50,
            "image_url": "https://example.com/image.jpg"
        }
        
        response = requests.post(f"{self.base_url}/events", json=event_data, headers=self.get_headers())
        self.assertEqual(response.status_code, 200, f"Failed to create event: {response.text}")
        data = response.json()
        self.event_id = data["id"]
        print(f"✅ Event created successfully with ID: {self.event_id}")
        return data
    
    def test_03_get_events(self):
        """Test getting all events"""
        response = requests.get(f"{self.base_url}/events")
        self.assertEqual(response.status_code, 200, f"Failed to get events: {response.text}")
        data = response.json()
        self.assertIsInstance(data, list)
        print(f"✅ Retrieved {len(data)} events successfully")
        return data
    
    def test_04_get_event_by_id(self):
        """Test getting a specific event by ID"""
        # First create an event if we don't have one
        if not self.event_id:
            event = self.test_02_create_event()
            self.event_id = event["id"]
        
        response = requests.get(f"{self.base_url}/events/{self.event_id}")
        self.assertEqual(response.status_code, 200, f"Failed to get event: {response.text}")
        data = response.json()
        self.assertEqual(data["id"], self.event_id)
        print(f"✅ Retrieved event by ID successfully: {data['title']}")
        return data
    
    def test_05_update_event(self):
        """Test updating an event"""
        # First create an event if we don't have one
        if not self.event_id:
            event = self.test_02_create_event()
            self.event_id = event["id"]
        
        update_data = {
            "title": f"Updated Test Event {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "description": "This event has been updated by automated testing"
        }
        
        response = requests.put(f"{self.base_url}/events/{self.event_id}", 
                               json=update_data, 
                               headers=self.get_headers())
        self.assertEqual(response.status_code, 200, f"Failed to update event: {response.text}")
        data = response.json()
        self.assertEqual(data["id"], self.event_id)
        self.assertEqual(data["title"], update_data["title"])
        self.assertEqual(data["description"], update_data["description"])
        print(f"✅ Event updated successfully: {data['title']}")
        return data
    
    def test_06_register_for_event(self):
        """Test registering for an event"""
        # First create an event if we don't have one
        if not self.event_id:
            event = self.test_02_create_event()
            self.event_id = event["id"]
        
        registration_data = {
            "user_name": "Test Attendee",
            "user_email": f"test.attendee.{datetime.now().strftime('%Y%m%d%H%M%S')}@example.com",
            "phone": "123-456-7890"
        }
        
        response = requests.post(f"{self.base_url}/events/{self.event_id}/register", 
                                json=registration_data)
        self.assertEqual(response.status_code, 200, f"Failed to register for event: {response.text}")
        data = response.json()
        self.assertEqual(data["event_id"], self.event_id)
        self.assertEqual(data["user_name"], registration_data["user_name"])
        self.assertEqual(data["user_email"], registration_data["user_email"])
        print(f"✅ Registered for event successfully: {data['user_name']}")
        return data
    
    def test_07_get_event_registrations(self):
        """Test getting registrations for an event"""
        # First create an event if we don't have one
        if not self.event_id:
            event = self.test_02_create_event()
            self.event_id = event["id"]
            # Register for the event
            self.test_06_register_for_event()
        
        response = requests.get(f"{self.base_url}/events/{self.event_id}/registrations", 
                               headers=self.get_headers())
        self.assertEqual(response.status_code, 200, f"Failed to get event registrations: {response.text}")
        data = response.json()
        self.assertIsInstance(data, list)
        print(f"✅ Retrieved {len(data)} registrations for event successfully")
        return data
    
    def test_08_get_users(self):
        """Test getting all users (admin only)"""
        response = requests.get(f"{self.base_url}/users", headers=self.get_headers())
        self.assertEqual(response.status_code, 200, f"Failed to get users: {response.text}")
        data = response.json()
        self.assertIsInstance(data, list)
        print(f"✅ Retrieved {len(data)} users successfully")
        return data
    
    def test_09_create_user(self):
        """Test creating a new user (admin only)"""
        user_data = {
            "name": "Test User",
            "email": f"test.user.{datetime.now().strftime('%Y%m%d%H%M%S')}@example.com",
            "phone": "123-456-7890",
            "role": "member",
            "password": "password123"
        }
        
        response = requests.post(f"{self.base_url}/users", json=user_data, headers=self.get_headers())
        self.assertEqual(response.status_code, 200, f"Failed to create user: {response.text}")
        data = response.json()
        print(f"✅ User created successfully: {data['name']} with role {data['role']}")
        return data
    
    def test_10_delete_event(self):
        """Test deleting an event"""
        # First create an event if we don't have one
        if not self.event_id:
            event = self.test_02_create_event()
            self.event_id = event["id"]
        
        response = requests.delete(f"{self.base_url}/events/{self.event_id}", 
                                  headers=self.get_headers())
        self.assertEqual(response.status_code, 200, f"Failed to delete event: {response.text}")
        data = response.json()
        self.assertIn("message", data)
        print(f"✅ Event deleted successfully: {data['message']}")
        # Clear the event_id since it's been deleted
        self.event_id = None
        return data

if __name__ == "__main__":
    # Run the tests in order
    test_suite = unittest.TestSuite()
    test_suite.addTest(ChurchManagementSystemTest('test_01_get_dashboard_stats'))
    test_suite.addTest(ChurchManagementSystemTest('test_02_create_event'))
    test_suite.addTest(ChurchManagementSystemTest('test_03_get_events'))
    test_suite.addTest(ChurchManagementSystemTest('test_04_get_event_by_id'))
    test_suite.addTest(ChurchManagementSystemTest('test_05_update_event'))
    test_suite.addTest(ChurchManagementSystemTest('test_06_register_for_event'))
    test_suite.addTest(ChurchManagementSystemTest('test_07_get_event_registrations'))
    test_suite.addTest(ChurchManagementSystemTest('test_08_get_users'))
    test_suite.addTest(ChurchManagementSystemTest('test_09_create_user'))
    test_suite.addTest(ChurchManagementSystemTest('test_10_delete_event'))
    
    runner = unittest.TextTestRunner(verbosity=2)
    runner.run(test_suite)
