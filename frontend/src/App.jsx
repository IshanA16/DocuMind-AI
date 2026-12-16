import remarkGfm from "remark-gfm";
import { useState } from "react";
import axios from "axios";
import ReactMarkdown from "react-markdown";
import { FileText, Send, Upload, Loader2 } from "lucide-react";
import "./App.css";

const API = import.meta.env.VITE_API_URL
  || "http://127.0.0.1:8000";

function App() {
  const [file, setFile] = useState(null);
 const [documentId, setDocumentId] = useState(
  () => localStorage.getItem("documentId") || ""
);

const [sessionToken, setSessionToken] = useState(
  () => localStorage.getItem("sessionToken") || ""
);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const uploadDocument = async () => {
    if (!file) return;

    setUploading(true);
    setError("");
    setDocumentId("");
    localStorage.removeItem("documentId");
    setSessionToken("");
    localStorage.removeItem("sessionToken");
    setMessages([]);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await axios.post(
        `${API}/upload`,
        formData
      );

      setDocumentId(response.data.document_id);
      setSessionToken(response.data.session_token);

localStorage.setItem(
  "sessionToken",
  response.data.session_token
);
      localStorage.setItem(
  "documentId",
  response.data.document_id
);
    } catch (err) {
      setError("Document upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const askQuestion = async () => {
    if (!question.trim() || !documentId || loading) return;

    const query = question;
    setQuestion("");
    setLoading(true);
    setError("");

    setMessages((prev) => [
      ...prev,
      { role: "user", content: query }
    ]);

    try {
   const response = await axios.post(`${API}/ask`, {
  query,
  document_id: documentId,
  session_token: sessionToken,
  history: messages.slice(-6).map((message) => ({
    role: message.role,
    content: message.content
  }))
});

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: response.data.answer,
          sources: response.data.sources
        }
      ]);
    } catch (err) {
      setError("Unable to generate an answer. Try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app">
      <aside className="sidebar">
        <h2>DocuMind AI</h2>
        <p>Intelligent Document Assistant</p>

        <h3>Upload Document</h3>

        <input
          type="file"
          accept=".pdf,.docx,.txt"
          disabled={uploading || loading}
          onChange={(e) => {
            setFile(e.target.files[0]);
            setDocumentId("");
            localStorage.removeItem("documentId");
            setSessionToken("");
            localStorage.removeItem("sessionToken");
            setMessages([]);
          }}
        />

        <button
          onClick={uploadDocument}
          disabled={!file || uploading || loading}
        >
          <Upload size={18} />
          {uploading ? "Processing..." : "Upload Document"}
        </button>

        {documentId && (
          <div className="success">
            <FileText size={18} />
            Document ready
          </div>
        )}

        <p>Powered by RAG, Qdrant and GPT-OSS</p>
      </aside>

      <main className="main">
        <header>
          <h1>Document Intelligence</h1>
          <p>Upload. Ask. Understand.</p>
        </header>

        <div className="chat">
          {messages.length === 0 && (
            <div className="welcome">
              <FileText size={48} />
              <h2>Chat with your documents</h2>
              <p>Upload a document to get started.</p>
            </div>
          )}

          {messages.map((message, index) => (
            <div
              key={index}
              className={`message ${message.role}`}
            >
              <strong>
                {message.role === "user" ? "You" : "DocuMind AI"}
              </strong>

              <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
              </ReactMarkdown>

              {message.sources?.map((source, i) => (
                <details key={i}>
                  <summary>Source {i + 1}</summary>
                  <p>{source.text}</p>
                </details>
              ))}
            </div>
          ))}

          {loading && (
            <p><Loader2 size={18} /> Generating answer...</p>
          )}

          {error && <p className="error">{error}</p>}
        </div>

        <form
          className="input-area"
          onSubmit={(e) => {
            e.preventDefault();
            askQuestion();
          }}
        >
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask anything about your document..."
            disabled={!documentId || loading}
          />

          <button
            type="submit"
            disabled={!documentId || loading || !question.trim()}
          >
            <Send size={20} />
          </button>
        </form>
      </main>
    </div>
  );
}

export default App;
