import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { api, unwrap, uploadResume } from "../api/client";
import { ApiError } from "../api/errors";
import type { components } from "../api/schema";
import {
  EMPLOYMENT_TYPES,
  type EmploymentType,
  type Profile as ProfileData,
} from "../api/types";
import TagInput from "../components/TagInput";
import { Card, ErrorBanner, Loading } from "../components/ui";

type ExperienceType = NonNullable<
  components["schemas"]["ExperienceEntry"]["experience_type"]
>;
type ProfileBody = components["schemas"]["CandidateProfileCreate"];

const EXPERIENCE_TYPES: { value: ExperienceType; label: string }[] = [
  { value: "full_time", label: "Full time" },
  { value: "internship", label: "Internship" },
  { value: "freelance", label: "Freelance" },
  { value: "contract", label: "Contract" },
  { value: "open_source", label: "Open source" },
  { value: "personal_project", label: "Personal project" },
  { value: "academic_project", label: "Academic project" },
];

type ExperienceDraft = {
  company: string;
  job_title: string;
  experience_type: ExperienceType;
  start_date: string;
  end_date: string;
  location: string;
  description: string;
};

type FormState = {
  phone: string;
  location: string;
  summary: string;
  graduation_year: string;
  linkedin_url: string;
  github_url: string;
  portfolio_url: string;
  desired_roles: string[];
  preferred_locations: string[];
  preferred_employment_types: EmploymentType[];
  skills: string[];
  experience: ExperienceDraft[];
};

const emptyExperience = (): ExperienceDraft => ({
  company: "",
  job_title: "",
  experience_type: "internship",
  start_date: "",
  end_date: "",
  location: "",
  description: "",
});

export function toForm(profile: ProfileData | null): FormState {
  return {
    phone: profile?.phone ?? "",
    location: profile?.location ?? "",
    summary: profile?.summary ?? "",
    graduation_year: profile?.graduation_year?.toString() ?? "",
    linkedin_url: profile?.linkedin_url ?? "",
    github_url: profile?.github_url ?? "",
    portfolio_url: profile?.portfolio_url ?? "",
    desired_roles: profile?.desired_roles ?? [],
    preferred_locations: profile?.preferred_locations ?? [],
    preferred_employment_types: (profile?.preferred_employment_types ??
      []) as EmploymentType[],
    skills: profile?.skills ?? [],
    experience: ((profile?.experience ?? []) as Partial<ExperienceDraft>[]).map(
      (entry) => ({
        company: entry.company ?? "",
        job_title: entry.job_title ?? "",
        experience_type: entry.experience_type ?? "internship",
        start_date: entry.start_date ?? "",
        end_date: entry.end_date ?? "",
        location: entry.location ?? "",
        description: entry.description ?? "",
      }),
    ),
  };
}

const orNull = (text: string) => (text.trim() ? text.trim() : null);

export function toBody(form: FormState): ProfileBody {
  const year = form.graduation_year.trim();

  return {
    phone: orNull(form.phone),
    location: orNull(form.location),
    summary: orNull(form.summary),
    graduation_year: year ? Number(year) : null,
    linkedin_url: orNull(form.linkedin_url),
    github_url: orNull(form.github_url),
    portfolio_url: orNull(form.portfolio_url),
    desired_roles: form.desired_roles,
    preferred_locations: form.preferred_locations,
    preferred_employment_types: form.preferred_employment_types,
    skills: form.skills,
    // a row without a title is an empty row, not an entry
    experience: form.experience
      .filter((entry) => entry.job_title.trim())
      .map((entry) => ({
        company: orNull(entry.company),
        job_title: entry.job_title.trim(),
        experience_type: entry.experience_type,
        start_date: orNull(entry.start_date),
        end_date: orNull(entry.end_date),
        location: orNull(entry.location),
        description: orNull(entry.description),
      })),
  };
}

function educationText(entry: unknown): string {
  if (!entry || typeof entry !== "object") return String(entry);

  return Object.values(entry)
    .filter((value): value is string => typeof value === "string" && value !== "")
    .join(" · ");
}

function ProfileForm({ profile }: { profile: ProfileData | null }) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState<FormState>(() => toForm(profile));
  const [validation, setValidation] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: async () => {
      const body = toBody(form);

      if (profile) {
        return unwrap(api.PATCH("/api/v1/profile/me", { body }));
      }

      return unwrap(api.POST("/api/v1/profile/", { body }));
    },
    onSuccess: (saved) => {
      queryClient.setQueryData(["profile"], saved);
      // matches depend on the profile
      queryClient.invalidateQueries({ queryKey: ["matched"] });
    },
  });

  function set<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    save.reset();
  }

  function setExperience(index: number, patch: Partial<ExperienceDraft>) {
    set(
      "experience",
      form.experience.map((entry, i) => (i === index ? { ...entry, ...patch } : entry)),
    );
  }

  function toggleType(type: EmploymentType) {
    const current = form.preferred_employment_types;

    set(
      "preferred_employment_types",
      current.includes(type) ? current.filter((t) => t !== type) : [...current, type],
    );
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();

    const year = form.graduation_year.trim();

    if (year && (!/^\d{4}$/.test(year) || Number(year) < 1990 || Number(year) > 2100)) {
      setValidation("Graduation year must be a year between 1990 and 2100.");
      return;
    }

    setValidation(null);
    save.mutate();
  }

  return (
    <form onSubmit={onSubmit} className="stack">
      <Card>
        <h2>About you</h2>
        <div className="grid-2">
          <div className="field">
            <label>
              Phone
              <input
                value={form.phone}
                autoComplete="tel"
                onChange={(event) => set("phone", event.target.value)}
              />
            </label>
          </div>
          <div className="field">
            <label>
              Location
              <input
                value={form.location}
                placeholder="City, Country"
                onChange={(event) => set("location", event.target.value)}
              />
            </label>
          </div>
          <div className="field">
            <label>
              Graduation year
              <input
                inputMode="numeric"
                value={form.graduation_year}
                placeholder="2027"
                onChange={(event) => set("graduation_year", event.target.value)}
              />
            </label>
            <span className="hint">Used to check "2026 batch" style job requirements.</span>
          </div>
        </div>
        <div className="field">
          <label>
            Summary
            <textarea
              rows={3}
              value={form.summary}
              onChange={(event) => set("summary", event.target.value)}
            />
          </label>
        </div>
      </Card>

      <Card>
        <h2>Links</h2>
        <div className="grid-2">
          <div className="field">
            <label>
              LinkedIn
              <input
                value={form.linkedin_url}
                placeholder="linkedin.com/in/you"
                onChange={(event) => set("linkedin_url", event.target.value)}
              />
            </label>
          </div>
          <div className="field">
            <label>
              GitHub
              <input
                value={form.github_url}
                placeholder="github.com/you"
                onChange={(event) => set("github_url", event.target.value)}
              />
            </label>
          </div>
          <div className="field">
            <label>
              Portfolio / website
              <input
                value={form.portfolio_url}
                onChange={(event) => set("portfolio_url", event.target.value)}
              />
            </label>
          </div>
        </div>
      </Card>

      <Card>
        <h2>What you are looking for</h2>
        <TagInput
          label="Desired roles"
          values={form.desired_roles}
          onChange={(values) => set("desired_roles", values)}
          placeholder="e.g. AI Intern"
        />
        <TagInput
          label="Preferred locations"
          values={form.preferred_locations}
          onChange={(values) => set("preferred_locations", values)}
          placeholder="e.g. Delhi, Remote"
        />
        <fieldset className="field">
          <legend>Job types</legend>
          <div className="checks">
            {EMPLOYMENT_TYPES.map((type) => (
              <label key={type.value} className="check">
                <input
                  type="checkbox"
                  checked={form.preferred_employment_types.includes(type.value)}
                  onChange={() => toggleType(type.value)}
                />
                {type.label}
              </label>
            ))}
          </div>
        </fieldset>
        <span className="hint">
          These only filter jobs when you turn on "Match my preferences" on the Jobs page.
        </span>
      </Card>

      <Card>
        <h2>Skills</h2>
        <TagInput
          label="Skills"
          values={form.skills}
          onChange={(values) => set("skills", values)}
          placeholder="e.g. Python"
        />
      </Card>

      <Card>
        <h2>Experience</h2>
        <p className="muted">
          Internships and jobs count towards the experience a job asks for.
        </p>
        {form.experience.map((entry, index) => (
          <div key={index} className="experience">
            <div className="grid-2">
              <div className="field">
                <label>
                  Title
                  <input
                    value={entry.job_title}
                    onChange={(event) =>
                      setExperience(index, { job_title: event.target.value })
                    }
                  />
                </label>
              </div>
              <div className="field">
                <label>
                  Company
                  <input
                    value={entry.company}
                    onChange={(event) => setExperience(index, { company: event.target.value })}
                  />
                </label>
              </div>
              <div className="field">
                <label>
                  Type
                  <select
                    value={entry.experience_type}
                    onChange={(event) =>
                      setExperience(index, {
                        experience_type: event.target.value as ExperienceType,
                      })
                    }
                  >
                    {EXPERIENCE_TYPES.map((type) => (
                      <option key={type.value} value={type.value}>
                        {type.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="field">
                <label>
                  Location
                  <input
                    value={entry.location}
                    onChange={(event) => setExperience(index, { location: event.target.value })}
                  />
                </label>
              </div>
              <div className="field">
                <label>
                  Start date
                  <input
                    type="date"
                    value={entry.start_date}
                    onChange={(event) =>
                      setExperience(index, { start_date: event.target.value })
                    }
                  />
                </label>
              </div>
              <div className="field">
                <label>
                  End date
                  <input
                    type="date"
                    value={entry.end_date}
                    onChange={(event) => setExperience(index, { end_date: event.target.value })}
                  />
                </label>
              </div>
            </div>
            <div className="field">
              <label>
                Description
                <textarea
                  rows={2}
                  value={entry.description}
                  onChange={(event) =>
                    setExperience(index, { description: event.target.value })
                  }
                />
              </label>
            </div>
            <button
              type="button"
              className="link danger"
              onClick={() =>
                set(
                  "experience",
                  form.experience.filter((_, i) => i !== index),
                )
              }
            >
              Remove
            </button>
          </div>
        ))}
        <button
          type="button"
          onClick={() => set("experience", [...form.experience, emptyExperience()])}
        >
          Add experience
        </button>
      </Card>

      {profile && profile.education.length > 0 && (
        <Card>
          <h2>Education</h2>
          <ul className="plain">
            {profile.education.map((entry, index) => (
              <li key={index}>{educationText(entry)}</li>
            ))}
          </ul>
          <span className="hint">Education is filled from your resume import.</span>
        </Card>
      )}

      {validation && (
        <p className="banner banner-error" role="alert">
          {validation}
        </p>
      )}
      <ErrorBanner error={save.error} />
      <div className="actions">
        <button type="submit" className="primary" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save profile"}
        </button>
        {save.isSuccess && <span className="ok">Saved</span>}
      </div>
    </form>
  );
}

function ResumePanel({ onImported }: { onImported: () => void }) {
  const queryClient = useQueryClient();
  const resumes = useQuery({
    queryKey: ["resumes"],
    queryFn: () => unwrap(api.GET("/api/v1/resumes/")),
  });

  const upload = useMutation({
    mutationFn: (file: File) => uploadResume(file),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["resumes"] }),
  });

  const remove = useMutation({
    mutationFn: (id: number) =>
      unwrap(api.DELETE("/api/v1/resumes/{resume_id}", { params: { path: { resume_id: id } } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["resumes"] }),
  });

  const analyze = useMutation({
    mutationFn: (id: number) =>
      unwrap(
        api.POST("/api/v1/resumes/{resume_id}/analyze", {
          params: { path: { resume_id: id } },
        }),
      ),
    onSuccess: (profile) => {
      queryClient.setQueryData(["profile"], profile);
      queryClient.invalidateQueries({ queryKey: ["matched"] });
      onImported();
    },
  });

  return (
    <Card>
      <h2>Resume</h2>
      <p className="muted">
        Upload a PDF. "Import to profile" reads it with AI and fills your skills, experience and
        education. It replaces what is in those sections.
      </p>
      <ErrorBanner error={upload.error ?? remove.error ?? analyze.error} />
      <input
        type="file"
        accept="application/pdf"
        aria-label="Upload resume"
        disabled={upload.isPending}
        onChange={(event) => {
          const file = event.target.files?.[0];

          if (file) upload.mutate(file);
          event.target.value = "";
        }}
      />
      {upload.isPending && <p className="muted">Uploading…</p>}
      {resumes.data && resumes.data.length > 0 && (
        <ul className="list">
          {resumes.data.map((resume) => (
            <li key={resume.id} className="row">
              <span>
                {resume.original_filename}{" "}
                <span className="muted">({Math.round(resume.file_size / 1024)} KB)</span>
              </span>
              <span className="row-actions">
                <button
                  type="button"
                  disabled={analyze.isPending}
                  onClick={() => analyze.mutate(resume.id)}
                >
                  {analyze.isPending && analyze.variables === resume.id
                    ? "Importing…"
                    : "Import to profile"}
                </button>
                <button
                  type="button"
                  className="link danger"
                  disabled={remove.isPending}
                  onClick={() => {
                    if (window.confirm(`Delete ${resume.original_filename}?`)) {
                      remove.mutate(resume.id);
                    }
                  }}
                >
                  Delete
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export default function Profile() {
  // changes when a resume import replaces the profile, which resets the form
  const [version, setVersion] = useState(0);

  const profile = useQuery({
    queryKey: ["profile"],
    queryFn: async (): Promise<ProfileData | null> => {
      try {
        return await unwrap(api.GET("/api/v1/profile/me"));
      } catch (error) {
        // no profile yet is normal for a new account
        if (error instanceof ApiError && error.status === 404) return null;
        throw error;
      }
    },
  });

  return (
    <div className="stack">
      <h1>Your profile</h1>
      {profile.isLoading && <Loading />}
      <ErrorBanner error={profile.error} />
      {profile.data === null && (
        <p className="banner banner-info">
          You have no profile yet. Fill it in below or import it from a resume.
        </p>
      )}
      {profile.data !== undefined && (
        <>
          <ResumePanel onImported={() => setVersion((v) => v + 1)} />
          <ProfileForm key={version} profile={profile.data} />
        </>
      )}
    </div>
  );
}
