"""
☁️ CLOUD NQ SIGNAL DETECTOR - EMAIL NOTIFICATIONS
==================================================

Tourne sur serveur cloud et envoie des emails quand signal détecté!

SETUP:
1. Install: pip install ib_insync pandas numpy python-dotenv
2. Create .env file with:
   EMAIL_TO=ton@email.com
   EMAIL_FROM=notif@email.com
   EMAIL_PASSWORD=ton_app_password
3. Deploy to Render.com or Railway.app
4. Let it run 24/7!
"""

# Python 3.14 fix
import asyncio
try:
    asyncio.get_event_loop()
except RuntimeError:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

import pandas as pd
import numpy as np
from datetime import datetime, time as dt_time
from ib_insync import IB, Future, util
import time as time_module
import os
from dotenv import load_dotenv
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Load environment variables
load_dotenv()


class EmailNotifier:
    """Send email notifications for trading signals"""
    
    def __init__(self):
        self.email_to = os.getenv('EMAIL_TO', 'your@email.com')
        self.email_from = os.getenv('EMAIL_FROM', 'nq.signals@gmail.com')
        self.email_password = os.getenv('EMAIL_PASSWORD', '')
        self.smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        self.smtp_port = int(os.getenv('SMTP_PORT', '587'))
    
    def send_signal_email(self, trade, phase):
        """Send email with trade signal"""
        
        # Create email subject
        subject = f"🚨 NQ SIGNAL - {trade['direction']} @ {trade['entry']:.2f}"
        
        # Create HTML email body
        html_body = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; }}
                .header {{ background-color: #4CAF50; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 20px; }}
                .signal-box {{ background-color: #f9f9f9; border-left: 4px solid #4CAF50; padding: 15px; margin: 10px 0; }}
                .price-levels {{ background-color: #e7f3ff; padding: 15px; margin: 10px 0; border-radius: 5px; }}
                .risk-reward {{ background-color: #fff3cd; padding: 15px; margin: 10px 0; border-radius: 5px; }}
                .footer {{ text-align: center; color: #888; padding: 20px; font-size: 12px; }}
                .important {{ color: #d32f2f; font-weight: bold; }}
                .positive {{ color: #4CAF50; font-weight: bold; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>🚨 NQ TRADE SIGNAL DETECTED</h1>
                <p>New trading opportunity - Act Now!</p>
            </div>
            
            <div class="content">
                <div class="signal-box">
                    <h2>📊 Signal Details</h2>
                    <p><strong>Direction:</strong> <span class="{'positive' if trade['direction']=='LONG' else 'important'}">{trade['direction']}</span></p>
                    <p><strong>Confidence:</strong> {trade['confidence']:.1f}%</p>
                    <p><strong>Contracts:</strong> {trade['contracts']}</p>
                    <p><strong>Phase:</strong> {phase}</p>
                    <p><strong>Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S EST')}</p>
                </div>
                
                <div class="price-levels">
                    <h2>💰 Price Levels</h2>
                    <p><strong>Entry:</strong> {trade['entry']:.2f}</p>
                    <p><strong>Target:</strong> <span class="positive">{trade['target']:.2f}</span> ({'+' if trade['direction']=='LONG' else '-'}{trade['target_dist']:.2f} pts)</p>
                    <p><strong>Stop Loss:</strong> <span class="important">{trade['stop']:.2f}</span> ({'-' if trade['direction']=='LONG' else '+'}{trade['stop_dist']:.2f} pts)</p>
                </div>
                
                <div class="risk-reward">
                    <h2>💵 Profit/Loss Potential</h2>
                    <p><strong>Risk:</strong> <span class="important">${trade['total_risk']:.2f}</span></p>
                    <p><strong>Reward:</strong> <span class="positive">${trade['total_reward']:.2f}</span></p>
                    <p><strong>Risk/Reward:</strong> {trade['rr_ratio']:.1f}:1</p>
                </div>
                
                <div style="background-color: #f44336; color: white; padding: 15px; margin: 20px 0; border-radius: 5px; text-align: center;">
                    <h3>⚡ ACTION REQUIRED</h3>
                    <p>Log into IBKR TWS and place this trade manually!</p>
                </div>
            </div>
            
            <div class="footer">
                <p>This is an automated signal from your NQ Trading System</p>
                <p>Always verify market conditions before placing trades</p>
            </div>
        </body>
        </html>
        """
        
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = self.email_from
            msg['To'] = self.email_to
            
            # Attach HTML
            html_part = MIMEText(html_body, 'html')
            msg.attach(html_part)
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.email_from, self.email_password)
                server.send_message(msg)
            
            print(f"✅ Email sent to {self.email_to}")
            return True
            
        except Exception as e:
            print(f"❌ Failed to send email: {e}")
            return False


class CloudSignalDetector:
    """Cloud-based signal detector with email notifications"""
    
    def __init__(self, phase='EVAL'):
        self.phase = phase
        self.notifier = EmailNotifier()
        self.ib = None
        self.nq = None
        self.trades_today = 0
        self.last_reset_date = datetime.now().date()
        
        # Set params based on phase
        if phase == 'EVAL':
            self.params = {
                'contracts': 1,
                'contracts_scaled': 3,
                'min_confidence': 50,
                'min_signal': 10,
                'rr': 3.0,
                'max_trades': 5,
                'time_window': ((9, 30), (11, 30))
            }
        else:  # FUNDED
            self.params = {
                'contracts': 2,
                'min_confidence': 50,
                'min_signal': 8,
                'rr': 2.5,
                'max_trades': 3,
                'time_window': ((9, 30), (12, 0))
            }
    
    def connect_ibkr(self):
        """Connect to IBKR"""
        try:
            if self.ib and self.ib.isConnected():
                return True
            
            print("🔌 Connecting to IBKR...")
            self.ib = IB()
            
            # For cloud: use IBKR Gateway IP
            # Locally: 127.0.0.1
            # Cloud: your_home_ip or use IBKR Cloud Connect
            host = os.getenv('IBKR_HOST', '127.0.0.1')
            port = int(os.getenv('IBKR_PORT', '7497'))
            
            self.ib.connect(host, port, clientId=11)
            
            # Get NQ contract
            nq_generic = Future('NQ', 'CME')
            contract_details = self.ib.reqContractDetails(nq_generic)
            contracts = [cd.contract for cd in contract_details if cd.contract.exchange == 'CME']
            contracts.sort(key=lambda x: x.lastTradeDateOrContractMonth)
            self.nq = contracts[0]
            
            print(f"✅ Connected! Contract: {self.nq.localSymbol}")
            return True
            
        except Exception as e:
            print(f"❌ Connection failed: {e}")
            return False
    
    def get_signal(self):
        """Get trading signal from current market data"""
        try:
            # Get recent bars
            bars = self.ib.reqHistoricalData(
                self.nq,
                endDateTime='',
                durationStr='2 D',
                barSizeSetting='5 mins',
                whatToShow='TRADES',
                useRTH=True,
                formatDate=1
            )
            
            if not bars or len(bars) < 20:
                return None
            
            df = util.df(bars)
            if 'date' in df.columns:
                df.set_index('date', inplace=True)
            
            # Get recent 20 bars
            recent = df.iloc[-20:]
            
            # Volume/momentum analysis
            volume_mean = recent['volume'].mean()
            if volume_mean == 0 or pd.isna(volume_mean):
                return None
            
            vol_ratio = recent['volume'].iloc[-1] / volume_mean
            price_chg = (recent['close'].iloc[-1] - recent['close'].iloc[0]) / recent['close'].iloc[0]
            
            # Generate signal
            if vol_ratio > 1.2 and price_chg > 0.001:
                score = min(50, vol_ratio * 20)
                bias = 'BULLISH'
            elif vol_ratio > 1.2 and price_chg < -0.001:
                score = -min(50, vol_ratio * 20)
                bias = 'BEARISH'
            else:
                return None
            
            # Calculate confidence
            confidence = min(70, vol_ratio * 30)
            
            # Check thresholds
            if confidence < self.params['min_confidence']:
                return None
            if abs(score) < self.params['min_signal']:
                return None
            
            # Calculate ATR
            atr = (recent['high'] - recent['low']).mean()
            current_price = recent['close'].iloc[-1]
            
            # Calculate trade levels
            return self.calculate_trade(bias, current_price, atr, confidence)
            
        except Exception as e:
            print(f"❌ Error getting signal: {e}")
            return None
    
    def calculate_trade(self, bias, entry, atr, confidence):
        """Calculate trade levels"""
        stop_mult = 0.4
        rr = self.params['rr']
        
        stop_dist = atr * stop_mult
        target_dist = stop_dist * rr
        
        if bias == 'BULLISH':
            direction = 'LONG'
            target = entry + target_dist
            stop = entry - stop_dist
        else:
            direction = 'SHORT'
            target = entry - target_dist
            stop = entry + stop_dist
        
        contracts = self.params['contracts']
        
        # Calculate P&L
        risk_per_contract = stop_dist * 20  # NQ multiplier
        reward_per_contract = target_dist * 20
        
        total_risk = (risk_per_contract * contracts) + (2.50 * 2 * contracts)
        total_reward = (reward_per_contract * contracts) - (2.50 * 2 * contracts)
        
        return {
            'direction': direction,
            'entry': entry,
            'target': target,
            'stop': stop,
            'contracts': contracts,
            'stop_dist': stop_dist,
            'target_dist': target_dist,
            'total_risk': total_risk,
            'total_reward': total_reward,
            'rr_ratio': rr,
            'confidence': confidence
        }
    
    def check_trading_hours(self):
        """Check if within trading window"""
        now = datetime.now().time()
        time_window = self.params['time_window']
        start = dt_time(*time_window[0])
        end = dt_time(*time_window[1])
        
        return start <= now <= end
    
    def reset_daily_counter(self):
        """Reset trade counter at start of new day"""
        today = datetime.now().date()
        if today != self.last_reset_date:
            self.trades_today = 0
            self.last_reset_date = today
            print(f"\n📅 New trading day - counter reset")
    
    def run(self):
        """Run cloud detector with email notifications"""
        print("\n" + "="*70)
        print("☁️ CLOUD NQ SIGNAL DETECTOR - RUNNING")
        print("="*70)
        print(f"\n📍 Phase: {self.phase}")
        print(f"📧 Email: {self.notifier.email_to}")
        print(f"⏰ Trading: {self.params['time_window'][0]} - {self.params['time_window'][1]}")
        print(f"📊 Max trades/day: {self.params['max_trades']}")
        print(f"\n🔄 Checking every 5 minutes...\n")
        
        while True:
            try:
                # Reset daily counter
                self.reset_daily_counter()
                
                # Check trading hours
                if not self.check_trading_hours():
                    print(f"⏸️  Outside hours ({datetime.now().strftime('%H:%M:%S')})")
                    time_module.sleep(300)  # 5 min
                    continue
                
                # Check max trades
                if self.trades_today >= self.params['max_trades']:
                    print(f"🛑 Max trades reached ({self.trades_today}/{self.params['max_trades']})")
                    time_module.sleep(1800)  # 30 min
                    continue
                
                # Connect to IBKR
                if not self.connect_ibkr():
                    print("⚠️ Reconnecting in 1 min...")
                    time_module.sleep(60)
                    continue
                
                # Get signal
                trade = self.get_signal()
                
                if trade:
                    print(f"\n🚨 SIGNAL DETECTED: {trade['direction']} @ {trade['entry']:.2f}")
                    
                    # Send email
                    if self.notifier.send_signal_email(trade, self.phase):
                        print("✅ Email notification sent!")
                        self.trades_today += 1
                        
                        # Wait 15 min to avoid duplicates
                        print("⏳ Waiting 15 min...")
                        time_module.sleep(900)
                    else:
                        print("⚠️ Email failed, retrying in 5 min...")
                        time_module.sleep(300)
                else:
                    print(f"✓ No signal ({datetime.now().strftime('%H:%M:%S')})")
                    time_module.sleep(300)  # 5 min
                    
            except KeyboardInterrupt:
                print("\n🛑 Shutting down...")
                break
            except Exception as e:
                print(f"❌ Error: {e}")
                print("⚠️ Retrying in 1 min...")
                time_module.sleep(60)
        
        # Cleanup
        if self.ib and self.ib.isConnected():
            self.ib.disconnect()
        print("\n✅ Stopped\n")


if __name__ == '__main__':
    import sys
    
    # Get phase from command line or env
    phase = sys.argv[1] if len(sys.argv) > 1 else os.getenv('TRADING_PHASE', 'EVAL')
    
    detector = CloudSignalDetector(phase=phase.upper())
    detector.run()
