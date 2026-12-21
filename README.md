# CampusVoice

Independent English + Telugu college voice-helpdesk starter.

## 🎥 Project Demo

[Watch CampusVoice Demo](https://drive.google.com/file/d/1KFjXEPJDnLGQ4ZeXo24PJ9i1_z-zrLOG/view?usp=drivesdk)

## First working feature
A browser-based voice loop:
1. Select English or Telugu.
2. Press **Start listening** and speak.
3. See the recognized transcript.
4. Send it to the FastAPI backend.
5. Hear the backend response through browser text-to-speech.

The first backend response is intentionally an echo/demo response. It is not yet an AI answer and must not be presented as college policy.

## Requirements
- Python 3.10+
- Node.js 20+
- A Chromium-based browser is recommended for the Web Speech API.
- Microphone permission enabled.

## Run on Windows PowerShell

### Backend
```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend (new terminal)
```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL, normally http://localhost:5173.

## Important limitations
- Browser speech recognition availability and Telugu support vary by browser/device.
- Speech recognition may use a browser/vendor cloud service; check its privacy terms before collecting real student data.
- The current `/api/voice-turn` endpoint is a demo echo, not an LLM or RAG implementation.
- Do not enter real phone numbers or sensitive student information in this starter.
