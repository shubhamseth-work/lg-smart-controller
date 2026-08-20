# LG Smart AC Controller

A simple web-based LG ThinQ Smart AC Controller built with **Python, FastAPI, and LG ThinQ API**.
## Prerequisites

Before running the application, make sure you have the following:

### Required

- **Python 3.10+**
- **LG ThinQ account**
- **LG ThinQ compatible Air Conditioner**
- LG AC already registered and connected to Wi-Fi in the **LG ThinQ mobile app**
- **LG ThinQ Personal Access Token (PAT)**
- Active internet connection

### Check Python

```bash
python3 --version
```
The application allows you to:

- View LG ThinQ Air Conditioners
- Check current AC status
- Turn AC ON/OFF
- Change AC temperature
- Increase/decrease temperature
- Change AC operating mode
- Change fan speed
- Control multiple ACs at the same time
- Refresh and retrieve the actual current AC status from LG ThinQ

---

## Tech Stack

- Python 3
- FastAPI
- Uvicorn
- Jinja2
- aiohttp
- python-dotenv
- thinqconnect
- LG ThinQ API

---

# Project Structure

```text
lg-smart-controller/
│
├── app.py
├── requirements.txt
├── .env
├── .gitignore
│
├── templates/
│   └── index.html
│
└── README.md
