import { useEffect, useRef, useState } from "react";
import { Mic, MicOff, Volume2, Headphones, GraduationCap, Send, RotateCcw } from "lucide-react";

const LANGUAGES = [
  { label: "English", code: "en-IN" },
  { label: "తెలుగు", code: "te-IN" }
];

export default function App() {
  const [language, setLanguage] = useState("en-IN");
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [messages, setMessages] = useState([
    { role: "assistant", text: "Hello! I'm CampusVoice, your MRDU college helpdesk assistant. You can ask me about courses, admissions, campuses, fees, and academic information in English or Telugu." }
  ]);
  const [status, setStatus] = useState("Ready");
  const recognitionRef = useRef(null);

  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setStatus("Speech recognition is not supported in this browser. Try Chrome.");
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.lang = language;
    recognition.onstart = () => { setListening(true); setStatus("Listening… speak now"); };
    recognition.onresult = (event) => {
      let finalText = "";
      let interimText = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const part = event.results[i][0].transcript;
        if (event.results[i].isFinal) finalText += part;
        else interimText += part;
      }
      setTranscript(finalText || interimText);
      if (finalText) setStatus("Speech captured");
    };
    recognition.onerror = (event) => {
      setStatus(event.error === "not-allowed" ? "Microphone permission was denied" : `Speech error: ${event.error}`);
      setListening(false);
    };
    recognition.onend = () => setListening(false);
    recognitionRef.current = recognition;
    return () => recognition.stop();
  }, [language]);

  function startListening() {
    if (!recognitionRef.current) {
      setStatus("Speech recognition is unavailable. Try Chrome on localhost.");
      return;
    }
    window.speechSynthesis?.cancel();
    setTranscript("");
    try { recognitionRef.current.start(); }
    catch { setStatus("Microphone is already active. Please wait and try again."); }
  }

  function stopListening() {
    recognitionRef.current?.stop();
    setListening(false);
  }

  function cleanTextForSpeech(text) {
    if (!text) return "";
    return text
      // Images: ![alt](url) -> alt (do not speak URL)
      .replace(/!\[([^\]]*)\]\([^)]*\)/g, "$1")
      // Links: [text](url) -> text (do not speak URL)
      .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
      // Headings: # Heading -> Heading
      .replace(/^\s{0,3}#{1,6}\s+/gm, "")
      // Bold / italic markers
      .replace(/\*\*([^*]+)\*\*/g, "$1")
      .replace(/__([^_]+)__/g, "$1")
      .replace(/\*([^*]+)\*/g, "$1")
      .replace(/(^|\s)_([^_]+)_(\s|$|[.,!?;:])/g, "$1$2$3")
      // Inline code / code fences: remove backticks, keep content
      .replace(/```[\s\S]*?```/g, (m) => m.replace(/```[a-zA-Z0-9_-]*\n?|```/g, ""))
      .replace(/`([^`]*)`/g, "$1")
      // Bullet and numbered list markers at line start
      .replace(/^\s*[-*+]\s+/gm, "")
      .replace(/^\s*\d+[.)]\s+/gm, "")
      // Any stray asterisks or underscores
      .replace(/[*`]/g, "")
      // Collapse newlines and repeated spaces naturally
      .replace(/\s+/g, " ")
      .trim();
  }

  function speak(text) {
    if (!("speechSynthesis" in window)) {
      setStatus("Speech output is not supported in this browser.");
      return;
    }
    const spokenText = cleanTextForSpeech(text);
    if (!spokenText) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(spokenText);
    utterance.lang = language;
    utterance.rate = 0.95;
    utterance.onstart = () => setStatus("Speaking response…");
    utterance.onend = () => setStatus("Ready");
    utterance.onerror = () => setStatus("Could not play speech. Check available voices.");
    window.speechSynthesis.speak(utterance);
  }

  async function sendTurn(text = transcript) {
    const question = text.trim();
    if (!question || busy) return;
    setMessages(prev => [...prev, { role: "user", text: question }]);
    setTranscript("");
    setBusy(true);
    setStatus("Sending to CampusVoice…");
    try {
      const response = await fetch("/api/voice-turn", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: question, language })
      });
      if (!response.ok) throw new Error(`Backend returned ${response.status}`);
      const data = await response.json();
      setMessages(prev => [...prev, { role: "assistant", text: data.reply, demo: data.mode === "demo-echo" }]);
      speak(data.reply);
    } catch (error) {
      const message = "I couldn't reach the CampusVoice server. Please check that the backend is running.";
      setMessages(prev => [...prev, { role: "assistant", text: message }]);
      setStatus(error.message);
    } finally {
      setBusy(false);
    }
  }

  function resetConversation() {
    window.speechSynthesis?.cancel();
    setMessages([{ role: "assistant", text: "Conversation reset. Ask me a question in English or Telugu." }]);
    setTranscript("");
    setStatus("Ready");
  }

  return (
    <main className="page">
      <header className="topbar">
        <div className="brand">
          <div className="brand-icon"><GraduationCap size={22}/></div>
          <div><strong>CampusVoice</strong><span>COLLEGE HELP DESK</span></div>
        </div>
        <div className="top-pill"><span className="live-dot"/> Independent voice assistant</div>
      </header>

      <section className="hero">
        <div className="eyebrow"><Headphones size={15}/> YOUR CAMPUS, ONE CONVERSATION AWAY</div>
        <h1>How can we help<br/><em>you today?</em></h1>
        <p>Speak naturally in English or Telugu. I'm here to help with college-related questions.</p>
      </section>

      <section className="workspace">
        <div className="conversation-head">
          <div><strong>Voice conversation</strong><span>{status}</span></div>
          <button className="icon-button" onClick={resetConversation} title="Reset conversation"><RotateCcw size={17}/></button>
        </div>
        <div className="messages" aria-live="polite">
          {messages.map((message, index) => (
            <div className={`message-row ${message.role}`} key={index}>
              <div className="avatar">{message.role === "assistant" ? <GraduationCap size={17}/> : "You"}</div>
              <div className="bubble">
                <span className="speaker">{message.role === "assistant" ? "CAMPUSVOICE" : "YOU"}</span>
                <p>{message.text}</p>
                {message.demo && <small>Demo response — not verified college information</small>}
              </div>
            </div>
          ))}
        </div>

        <div className="controls">
          <div className="language-switch" aria-label="Choose language">
            {LANGUAGES.map(item => <button key={item.code} className={language === item.code ? "selected" : ""} onClick={() => { setLanguage(item.code); setStatus(`Language set to ${item.label}`); }}>{item.label}</button>)}
          </div>
          <div className="mic-area">
            <button className={`mic-button ${listening ? "listening" : ""}`} onClick={listening ? stopListening : startListening} disabled={busy}>
              {listening ? <MicOff size={25}/> : <Mic size={25}/>}
            </button>
            <strong>{listening ? "Listening…" : "Tap to speak"}</strong>
            <span>{listening ? "Tap again to stop" : "Your microphone stays off until you tap"}</span>
          </div>
          <div className="input-row">
            <input value={transcript} onChange={e => setTranscript(e.target.value)} onKeyDown={e => e.key === "Enter" && sendTurn()} placeholder="Or type your question here…" aria-label="Question"/>
            <button className="send-button" onClick={() => sendTurn()} disabled={!transcript.trim() || busy}><Send size={17}/></button>
          </div>
          <div className="footnote"><Volume2 size={14}/> Responses are spoken aloud. Browser voice availability may vary by language.</div>
        </div>
      </section>
      <footer>CampusVoice · Early prototype · Do not rely on demo answers for official college policies</footer>
    </main>
  );
}
