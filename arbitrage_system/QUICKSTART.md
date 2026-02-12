# Arbitrage Hunter - Quick Start Guide

## 🚀 Running the Application

### **1. Activate Virtual Environment**
```powershell
cd d:\NLP_Projects\Anti-gravity-test\arbitrage_system
.\venv\Scripts\activate.ps1
```

### **2. Start the Server**
```powershell
python server.py
```

You should see:
```
INFO: Uvicorn running on http://0.0.0.0:8000
```

### **3. Open in Browser**
```
http://localhost:8000
```

---

## ✨ What's New

### **Professional UI Design**
- 🎨 Modern gradient backgrounds (purple → violet)
- ✨ Smooth animations & transitions  
- 📊 Animated score bars with color coding
- 💎 Premium glass-morphism effects
- 📱 Fully responsive design

### **Features**
- Enter any product name
- Select marketplace (US, UK, DE, IT, FR)
- Click "Analyze Product"
- See instant results with:
  - Demand Score
  - Profit Potential
  - Social Trend
  - Quality Score
  - Competition Analysis
  - Liquidity Metrics
  - Margin Sustainability
  - Clear Recommendations (Strong Buy, Good, Neutral, Avoid)

### **Current Status**
- ✅ UI fully functional
- ✅ Mock data for testing (generates smart fake data based on product name)
- ⏳ Real web scraping (coming soon - requires Playwright browser setup)

---

## 🎯 Example Products to Try

- "Bluetooth Speaker"
- "Stainless Steel Water Bottle"
- "Wireless Earbuds"
- "Yoga Mat"
- "Phone Case"

Each product will show different scores!

---

## 🔧 Troubleshooting

**Server not starting?**
- Make sure venv is activated
- Check all dependencies installed: `pip install -r requirements.txt`

**Can't access localhost:8000?**
- Use `http://localhost:8000` NOT `http://0.0.0.0:8000`
- Or try `http://127.0.0.1:8000`

**Want real data?**
- Replace mock endpoint in `server.py` with actual `analyze_product()` call
- Requires Playwright browser installation
