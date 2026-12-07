import { useEffect, useRef, useState } from 'react';
import { Bot, Send, Sparkles, Trash2, User } from 'lucide-react';
import api from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function ChatbotPage() {
  const { user } = useAuth();
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [typing, setTyping] = useState(false);
  const bottomRef = useRef(null);

  const quickPrompts =
    user?.role === 'student'
      ? [
          'What is my current CGPA?',
          'How much attendance do I have?',
          'How is my academic performance?',
          'Which subjects need improvement?',
          'How can I improve my GPA?',
          'Is my certificate application approved?',
        ]
      : [
          'Show institutional academic summary',
          'Check student 22CS101 CGPA and performance',
          'Check student 22EC105 risk and attendance',
          'How many pending certificate applications exist?',
        ];

  const loadHistory = async () => {
    const { data } = await api.get('/chatbot/history');
    setMessages(data || []);
  };

  useEffect(() => {
    loadHistory().catch(() => {});
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, typing]);

  const sendMessage = async (text) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    setInput('');
    const optimisticUser = {
      id: `temp-${Date.now()}`,
      sender: 'user',
      message: trimmed,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUser]);
    setTyping(true);
    try {
      const { data } = await api.post('/chatbot/message', { message: trimmed });
      setMessages((prev) => [...prev, data]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          sender: 'assistant',
          message: err.response?.data?.detail || 'Sorry, I could not process that request right now.',
        },
      ]);
    } finally {
      setTyping(false);
    }
  };

  const handleClear = async () => {
    await api.delete('/chatbot/history');
    setMessages([]);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-[#0F274A] flex items-center gap-2">
            <Bot className="w-6 h-6 text-[#0D9488]" />
            Smart Academic Assistant
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Role-scoped AI assistant backed by live database records for grades, attendance, ML predictions, and certificates
          </p>
        </div>
        <button onClick={handleClear} className="btn-secondary self-start sm:self-auto">
          <Trash2 className="w-4 h-4" /> Clear Conversation
        </button>
      </div>

      {/* Quick Suggestions */}
      <div className="flex flex-wrap gap-2">
        {quickPrompts.map((q) => (
          <button
            key={q}
            onClick={() => sendMessage(q)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium bg-white border border-slate-200 text-[#0F274A] hover:bg-blue-50 hover:border-blue-300 transition-colors cursor-pointer"
          >
            <Sparkles className="w-3 h-3 text-[#0D9488]" />
            {q}
          </button>
        ))}
      </div>

      {/* Chat Window */}
      <div className="card-surface flex flex-col h-[540px] overflow-hidden">
        <div className="flex-1 p-5 overflow-y-auto space-y-4 bg-slate-50/60">
          {messages.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center max-w-md mx-auto">
              <div className="w-12 h-12 rounded-2xl bg-[#0F274A] text-white flex items-center justify-center mb-3">
                <Bot className="w-6 h-6" />
              </div>
              <p className="text-sm font-bold text-[#0F274A]">Hello, {user?.full_name}!</p>
              <p className="text-xs text-slate-500 mt-1">
                Ask me anything about your CGPA, internal marks, attendance, subject improvement tips,
                ML predictions, or certificate status. Click any quick prompt above to start!
              </p>
            </div>
          )}

          {messages.map((m) => (
            <div
              key={m.id}
              className={`flex items-start gap-3 ${m.sender === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              {m.sender === 'assistant' && (
                <div className="w-8 h-8 rounded-xl bg-[#0D9488] text-white flex items-center justify-center shrink-0">
                  <Bot className="w-4 h-4" />
                </div>
              )}
              <div
                className={`max-w-[80%] rounded-2xl px-4 py-3 text-xs leading-relaxed whitespace-pre-line ${
                  m.sender === 'user'
                    ? 'bg-[#0F274A] text-white rounded-br-none'
                    : 'bg-white border border-slate-200 text-slate-800 rounded-bl-none shadow-xs'
                }`}
              >
                {m.message}
              </div>
              {m.sender === 'user' && (
                <div className="w-8 h-8 rounded-xl bg-[#1D4ED8] text-white flex items-center justify-center shrink-0">
                  <User className="w-4 h-4" />
                </div>
              )}
            </div>
          ))}

          {typing && (
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-xl bg-[#0D9488] text-white flex items-center justify-center shrink-0">
                <Bot className="w-4 h-4" />
              </div>
              <div className="bg-white border border-slate-200 rounded-2xl px-4 py-2.5 text-xs text-slate-500 italic">
                Smart Academic Assistant is analyzing your academic records...
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          className="p-3 bg-white border-t border-slate-200 flex items-center gap-2"
        >
          <input
            className="input-field flex-1"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask Smart Academic Assistant about GPA, attendance, marks, or certificates..."
          />
          <button type="submit" disabled={!input.trim() || typing} className="btn-primary shrink-0">
            <Send className="w-4 h-4" /> Send
          </button>
        </form>
      </div>
    </div>
  );
}
