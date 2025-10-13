import json
import boto3
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import requests

class MorningPaper:
    def __init__(self, config_file='config.json'):
        with open(config_file, 'r') as f:
            self.config = json.load(f)
        
        self.ses_client = boto3.client('ses', region_name=self.config.get('aws_region', 'us-east-1'))
        
    def get_noaa_weather(self, lat, lon):
        """Fetch weather from NOAA API"""
        try:
            # Get grid point
            point_url = f"https://api.weather.gov/points/{lat},{lon}"
            headers = {'User-Agent': 'MorningPaper/1.0'}
            point_response = requests.get(point_url, headers=headers, timeout=10)
            point_data = point_response.json()
            
            # Get forecast
            forecast_url = point_data['properties']['forecast']
            forecast_response = requests.get(forecast_url, headers=headers, timeout=10)
            forecast_data = forecast_response.json()
            
            # Get current period (today)
            periods = forecast_data['properties']['periods']
            today = periods[0] if periods else {}
            
            return {
                'location': point_data['properties']['relativeLocation']['properties']['city'],
                'state': point_data['properties']['relativeLocation']['properties']['state'],
                'temp': today.get('temperature', 'N/A'),
                'unit': today.get('temperatureUnit', 'F'),
                'forecast': today.get('shortForecast', 'No forecast available'),
                'detailed': today.get('detailedForecast', '')
            }
        except Exception as e:
            return {
                'location': 'Unknown',
                'state': '',
                'temp': 'N/A',
                'unit': 'F',
                'forecast': f'Error: {str(e)}',
                'detailed': ''
            }
    
    def generate_html(self):
        """Generate HTML from template"""
        # Load template
        with open('template.html', 'r', encoding='utf-8') as f:
            template = f.read()
        
        # Get current date
        now = datetime.now()
        date_str = now.strftime('%A, %B %d, %Y')
        
        # Get weather for configured locations
        weather_sections = ''
        for location in self.config.get('locations', []):
            weather = self.get_noaa_weather(location['lat'], location['lon'])
            weather_sections += f"""
            <div class="weather-card">
                <h3>{weather['location']}, {weather['state']}</h3>
                <p class="temp">{weather['temp']}°{weather['unit']}</p>
                <p class="forecast">{weather['forecast']}</p>
            </div>
            """
        
        # Replace placeholders
        html = template.replace('{{DATE}}', date_str)
        html = html.replace('{{WEATHER}}', weather_sections)
        html = html.replace('{{TITLE}}', self.config.get('paper_title', 'Morning Paper'))
        
        return html
    
    def send_email(self, html_content):
        """Send email via AWS SES"""
        sender = self.config.get('sender_email')
        recipient = self.config.get('recipient_email')
        subject = self.config.get('email_subject', f"Morning Paper - {datetime.now().strftime('%B %d, %Y')}")
        
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = sender
        msg['To'] = recipient
        
        html_part = MIMEText(html_content, 'html')
        msg.attach(html_part)
        
        try:
            response = self.ses_client.send_raw_email(
                Source=sender,
                Destinations=[recipient],
                RawMessage={'Data': msg.as_string()}
            )
            print(f"Email sent! Message ID: {response['MessageId']}")
            return True
        except Exception as e:
            print(f"Error sending email: {str(e)}")
            return False
    
    def generate_and_send(self):
        """Generate and send the paper"""
        print("Generating morning paper...")
        html_content = self.generate_html()
        
        # Save locally for testing
        if self.config.get('save_local', False):
            with open('index.html', 'w', encoding='utf-8') as f:
                f.write(html_content)
            print("Saved to morning_paper.html")
        
        print("Sending email...")
        return self.send_email(html_content)


if __name__ == '__main__':
    paper = MorningPaper('config.json')
    paper.generate_and_send()
