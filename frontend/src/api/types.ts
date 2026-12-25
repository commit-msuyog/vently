import type { components } from "./schema";

type Schemas = components["schemas"];

export type Application = Schemas["ApplicationResponse"];
export type JobSummary = Schemas["JobSummary"];
export type MatchedJob = Schemas["MatchedJobResponse"];
export type Profile = Schemas["CandidateProfileResponse"];
export type Resume = Schemas["ResumeResponse"];
export type User = Schemas["UserResponse"];
export type ApplicationStatus = Schemas["ApplicationStatusUpdate"]["status"];
export type ExperienceEntry = Schemas["ExperienceEntry"];

export type EmploymentType = "internship" | "full_time" | "part_time" | "contract";

// these endpoints have no response model in the backend
export type LoginResponse = { access_token: string; token_type: string };

export type DiscoverResult = {
  saved_count?: number;
  analyzed_count?: number;
  sources?: Record<string, number>;
  source_errors?: Record<string, string>;
  analysis_errors?: Record<string, string>;
};

export type FillItem = {
  field: { label?: string; name?: string; id?: string; placeholder?: string };
  status: string;
  reason?: string;
};

export type FillResult = {
  total_fields?: number;
  filled?: number;
  uploaded?: number;
  selected?: number;
  skipped?: number;
  failed?: number;
  results?: FillItem[];
};

export const APPLICATION_STATUSES: ApplicationStatus[] = [
  "saved",
  "applied",
  "interview",
  "rejected",
  "offer",
  "withdrawn",
];

export const EMPLOYMENT_TYPES: { value: EmploymentType; label: string }[] = [
  { value: "internship", label: "Internship" },
  { value: "full_time", label: "Full time" },
  { value: "part_time", label: "Part time" },
  { value: "contract", label: "Contract" },
];
