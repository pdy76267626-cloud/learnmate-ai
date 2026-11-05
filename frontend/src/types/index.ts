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
  created_at: string;
};

// 서버(max_upload_mb)와 동일하게 유지
export const MAX_UPLOAD_MB = 20;
