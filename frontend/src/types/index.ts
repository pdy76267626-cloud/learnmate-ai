export type User = {
  id: string;
  email: string;
  nickname: string;
};

export const SUBJECTS = ["Python", "AI/ML", "Deep Learning", "RAG/LLM", "Computer Vision", "기타"] as const;
export type Subject = (typeof SUBJECTS)[number];

export type DocStatus = "processing" | "completed" | "failed";

export type DocumentItem = {
  id: string;
  title: string;
  file_type: "pdf" | "txt";
  subject: string;
  status: DocStatus;
  error_message: string | null;
  chunk_count: number;
  concepts: string[];
  summary_status: SummaryStatus | null;
  created_at: string;
};

export type SummaryStatus = "processing" | "completed" | "failed";

export type DocumentDetail = DocumentItem & {
  summary: string | null;
  summary_error: string | null;
};

export type Note = {
  id: string;
  document_id: string | null;
  title: string;
  content: string;
  note_type: "summary" | "memo";
  created_at: string;
  updated_at: string;
};

export const MAX_NOTE_CHARS = 20000;

// 서버(max_upload_mb)와 동일하게 유지
export const MAX_UPLOAD_MB = 20;

export type Source = {
  document_id: string;
  title: string;
  page: number | null;
  snippet: string;
  score: number;
};

export type ChatStatus = "answered" | "no_evidence" | "no_documents";

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  status: ChatStatus | null;
  sources: Source[];
};

export type SessionItem = {
  id: string;
  title: string;
  created_at: string;
  last_message_at: string;
};

export type ChatReply = {
  session_id: string;
  status: ChatStatus;
  answer: string;
  sources: Source[];
  top_score: number | null;
};

export const MAX_QUESTION_CHARS = 1000;
