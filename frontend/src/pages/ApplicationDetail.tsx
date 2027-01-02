import { ChromeImport, type Capture } from "../components/ChromeImport";
import { BrowserFill } from "../components/BrowserFill";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { api, unwrap } from "../api/client";
import {
  APPLICATION_STATUSES,
  type Application,
  type ApplicationStatus,
  type FillItem,
} from "../api/types";
import { Card, ErrorBanner, Loading, StatusBadge } from "../components/ui";
import {
  asFillResult,
  fieldLabel,
  fieldsNeedingYou,
  filledCount,
  isRunning,
  prettyStatus,
  stepsFor,
} from "../lib/applications";

function Steps({ application }: { application: Application }) {
  return (
    <ol className="steps">
      {stepsFor(application).map((step, index) => (
        <li key={step.key} className={`step step-${step.state}`}>
          <span className="step-number">{step.state === "done" ? "✓" : index + 1}</span>
          <span>
            <strong>{step.title}</strong>
            {step.state === "active" && <span className="hint">{step.hint}</span>}
          </span>
        </li>
      ))}
    </ol>
  );
}

function PrepareCard({ application }: { application: Application }) {
  const queryClient = useQueryClient();
  const [url, setUrl] = useState(application.preparation_data?.["capture_id"] ? "" : application.application_url ?? "");

  const resumes = useQuery({
    queryKey: ["resumes"],
    queryFn: () => unwrap(api.GET("/api/v1/resumes/")),
  });
  const [resumeId, setResumeId] = useState("");

  const prepare = useMutation({
    mutationFn: ({force, scan}: {force: boolean; scan?: Capture}) =>
      unwrap(
        api.POST("/api/v1/applications/{job_id}/prepare", {
          params: { path: { job_id: application.job_id } },
          body: {
            force,
            browser_capture: scan,
            application_url: scan ? undefined : url.trim() || undefined,
            resume_id: resumeId ? Number(resumeId) : undefined,
          },
        }),
      ),
    onSuccess: (updated) => {
      queryClient.setQueryData(["application", application.id], updated);
      queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });

  const running = application.preparation_status === "running";
  const started = application.preparation_status !== "not_started";
  const saveOnly = !started;
  const canForce = prepare.error?.message.includes("force=true");
  const review = application.preparation_data as
    | { review_fields?: FillItem[]; fill_result?: { total_fields?: number } }
    | null;
  const prefill = asFillResult(application.preparation_data?.["fill_result"]);

  return (
    <Card>
      <div className="card-head">
        <h2>1. Prepare</h2>
        <StatusBadge value={application.preparation_status} />
      </div>
      {running && <p className="muted">Reading the application form… this takes a few seconds.</p>}
      {application.preparation_status === "failed" && (
        <p className="banner banner-error" role="alert">
          {application.preparation_error ?? "Preparing failed."}
        </p>
      )}
      {application.preparation_status === "prepared" && prefill && (
        <p>
          Vently found <strong>{prefill.total_fields ?? 0}</strong> fields on the form and can
          fill <strong>{filledCount(prefill)}</strong> of them.
          {(review?.review_fields?.length ?? 0) > 0 &&
            ` ${review?.review_fields?.length} need your attention.`}
        </p>
      )}

      <details>
        <summary>{saveOnly ? "Options" : "Prepare again with different options"}</summary>
        <div className="grid-2">
          <div className="field">
            <label>
              Application form URL (optional)
              <input
                value={url}
                placeholder={application.application_url ?? application.job?.job_url ?? ""}
                onChange={(event) => setUrl(event.target.value)}
              />
            </label>
            <span className="hint">Use this if the form is on a different page than the job post.</span>
          </div>
          {resumes.data && resumes.data.length > 0 && (
            <div className="field">
              <label>
                Resume to upload
                <select value={resumeId} onChange={(event) => setResumeId(event.target.value)}>
                  <option value="">Most recent</option>
                  {resumes.data.map((resume) => (
                    <option key={resume.id} value={resume.id}>
                      {resume.original_filename}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          )}
        </div>
      </details>

      <ChromeImport job={application.job ? application.job.title + " at " + application.job.company : "this job"}
        disabled={running || prepare.isPending}
        onImport={scan => prepare.mutate({force: false, scan})} />
      <ErrorBanner error={prepare.error} />
      <div className="actions">
        <button
          type="button"
          className={started ? "" : "primary"}
          disabled={running || prepare.isPending}
          onClick={() => prepare.mutate({force: false})}
        >
          {started ? "Prepare again" : "Prepare application"}
        </button>
        {canForce && (
          <button type="button" className="danger" onClick={() => prepare.mutate({force: true, scan: prepare.variables?.scan})}>
            Prepare anyway
          </button>
        )}
      </div>
    </Card>
  );
}

function ReviewCard({ application }: { application: Application }) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState(
    application.approved_cover_letter ?? application.generated_cover_letter ?? "",
  );

  const [answers, setAnswers] = useState<Record<string, string>>({});
  const review = useMutation({
    mutationFn: (status: "approved" | "rejected") =>
      unwrap(
        api.PATCH("/api/v1/applications/{application_id}/review", {
          params: { path: { application_id: application.id } },
          body: {
            review_status: status,
            answers: status === "approved" ? answers : undefined,
            approved_cover_letter: status === "approved" ? draft : undefined,
          },
        }),
      ),
    onSuccess: (updated) => {
      queryClient.setQueryData(["application", application.id], updated);
      queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });

  const approved = application.review_status === "approved";
  const fields = ((application.preparation_data?.["review_fields"] ?? []) as
    (FillItem & { candidate_key?: string; field: { type?: string; tag?: string } })[])
    .filter(item => item.candidate_key !== "cover_letter");
  const pending = application.review_status === "pending_review";

  return (
    <Card>
      <div className="card-head">
        <h2>2. Review the cover letter</h2>
        <StatusBadge value={application.review_status} />
      </div>
      <p className="muted">
        This was written from the job post and your profile. Change anything you like. Check all facts and availability before using it.
      </p>
      <div className="field">
        <label>
          Cover letter
          <textarea
            rows={12}
            value={draft}
            maxLength={10000}
            onChange={(event) => setDraft(event.target.value)}
          />
        </label>
      </div>
      {pending && fields.map(({ field }, i) => {
        const label = field.label;
        if (!label || fields.filter(x => x.field.label === label).length !== 1 ||
            !["", "text", "email", "url", "tel", "number", "date"].includes(field.type ?? "")) return null;
        return <label className="field" key={i}>{label}
          <input placeholder="Optional answer for this application" maxLength={3000}
            value={answers[label] ?? ""}
            onChange={e => setAnswers({ ...answers, [label]: e.target.value })} />
        </label>;
      })}
      <ErrorBanner error={review.error} />
      <div className="actions">
        <button
          type="button"
          className="primary"
          disabled={!pending || !draft.trim() || review.isPending}
          onClick={() => review.mutate("approved")}
        >
          {approved ? "Approved" : "Approve letter and answers"}
        </button>
        <button type="button" disabled={!pending || review.isPending} onClick={() => review.mutate("rejected")}>
          Reject
        </button>
      </div>

      {fields.length > 0 && (
        <details>
          <summary>{fields.length} fields without a profile match</summary>
          <ul className="plain">
            {fields.map((item, index) => (
              <li key={index}>
                {fieldLabel(item)} <span className="muted">· {item.reason}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </Card>
  );
}

function FillCard({ application }: { application: Application }) {
  const queryClient = useQueryClient();

  const fill = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/applications/{application_id}/fill", {
          params: { path: { application_id: application.id } },
        }),
      ),
    onSuccess: (updated) => {
      queryClient.setQueryData(["application", application.id], updated);
    },
  });

  const running = application.fill_status === "running";
  const result = asFillResult(application.preparation_data?.["approved_fill_result"]);
  const needsYou = fieldsNeedingYou(result);
  if (application.preparation_data?.["capture_id"]) {
    return <Card>
      <h2>3. Fill the signed-in tab</h2>
      <p>Check that {application.application_url} is the employer’s form before sending
        your details. Review the original tab and submit there yourself.</p>
      <BrowserFill id={application.id} />
      <p className="muted">Missing button? Reload the extension and refresh Vently.
        If the page changed or 15 minutes passed, scan and import again.</p>
    </Card>;
  }
  const formUrl = application.application_url ?? application.job?.job_url;

  return (
    <Card>
      <div className="card-head">
        <h2>3. Fill the form</h2>
        <StatusBadge value={application.fill_status} />
      </div>
      <p className="muted">
        Vently never submits for you. A visible local browser keeps the filled form open.
        Opening the link separately starts a fresh page.
      </p>
      {application.preparation_data?.["headless"] === true && (
        <p role="status" className="banner">The server closed its browser. Values may be lost.
          Use the Vently Chrome extension or run the backend locally with PLAYWRIGHT_HEADLESS=false.</p>
      )}
      {running && <p className="muted">Filling the form…</p>}
      {application.fill_status === "failed" && (
        <p className="banner banner-error" role="alert">
          {application.fill_error ?? "Filling failed."}
        </p>
      )}
      {application.fill_status === "filled" && result && (
        <>
          <p>
            Filled <strong>{filledCount(result)}</strong> of{" "}
            <strong>{result.total_fields ?? 0}</strong> fields.
            {needsYou.length > 0 ? " These are left for you:" : " Check all answers before submitting."}
          </p>
          {needsYou.length > 0 && (
            <ul className="plain">
              {needsYou.map((item, index) => (
                <li key={index}>
                  {fieldLabel(item)} <span className="muted">· {item.reason}</span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
      <ErrorBanner error={fill.error} />
      {!running && <BrowserFill id={application.id} />}
      <div className="actions">
        <button
          type="button"
          className="primary"
          disabled={running || fill.isPending}
          onClick={() => fill.mutate()}
        >
          {application.fill_status === "filled" || application.fill_status === "failed"
            ? "Fill again"
            : "Fill the form"}
        </button>
        {formUrl && (
          <a className="button" href={formUrl} target="_blank" rel="noopener noreferrer">
            Open the form
          </a>
        )}
      </div>
    </Card>
  );
}

function TrackCard({ application }: { application: Application }) {
  const queryClient = useQueryClient();

  const setStatus = useMutation({
    mutationFn: (status: ApplicationStatus) =>
      unwrap(
        api.PATCH("/api/v1/applications/{application_id}/status", {
          params: { path: { application_id: application.id } },
          body: { status },
        }),
      ),
    onSuccess: (updated) => {
      queryClient.setQueryData(["application", application.id], updated);
      queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });

  return (
    <Card>
      <div className="card-head">
        <h2>4. Submit and track</h2>
        <StatusBadge value={application.status} />
      </div>
      <p className="muted">
        Check the form, submit it yourself on the company's site, then mark it as applied here.
      </p>
      <ErrorBanner error={setStatus.error} />
      <div className="actions">
        {application.status === "saved" && (
          <button
            type="button"
            className="primary"
            disabled={setStatus.isPending}
            onClick={() => setStatus.mutate("applied")}
          >
            I submitted it, mark as applied
          </button>
        )}
        <label className="inline">
          Status
          <select
            value={application.status}
            disabled={setStatus.isPending}
            onChange={(event) => setStatus.mutate(event.target.value as ApplicationStatus)}
          >
            {APPLICATION_STATUSES.map((status) => (
              <option key={status} value={status}>
                {prettyStatus(status)}
              </option>
            ))}
          </select>
        </label>
      </div>
    </Card>
  );
}

export default function ApplicationDetail() {
  const { id } = useParams();
  const applicationId = Number(id);
  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: ["application", applicationId],
    enabled: Number.isInteger(applicationId),
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/applications/{application_id}", {
          params: { path: { application_id: applicationId } },
        }),
      ),
    // keep asking while the server works in the background
    refetchInterval: (state) => (state.state.data && isRunning(state.state.data) ? 2000 : false),
  });

  const application = query.data;
  const wasRunning = useRef(false);

  // when a background task ends, the lists on other pages are out of date
  useEffect(() => {
    if (!application) return;

    const running = isRunning(application);

    if (wasRunning.current && !running) {
      queryClient.invalidateQueries({ queryKey: ["applications"] });
    }

    wasRunning.current = running;
  }, [application, queryClient]);

  if (query.isLoading) return <Loading />;

  if (query.error || !application) {
    return (
      <div className="stack">
        <ErrorBanner error={query.error ?? new Error("Application not found.")} />
        <Link to="/applications">Back to applications</Link>
      </div>
    );
  }

  const prepared = application.preparation_status === "prepared";
  const approved = application.review_status === "approved";

  return (
    <div className="stack">
      <p>
        <Link to="/applications">← Applications</Link>
      </p>
      <div>
        <h1>{application.job?.title ?? `Job ${application.job_id}`}</h1>
        <p className="muted">
          {application.job?.company}
          {application.job?.location ? ` · ${application.job.location}` : ""}
          {application.match_score != null && ` · match ${Math.round(application.match_score)}/100`}
        </p>
      </div>

      <Steps application={application} />
      <PrepareCard application={application} />
      {prepared && (
        <ReviewCard
          key={`${application.id}:${application.generated_cover_letter ?? ""}`}
          application={application}
        />
      )}
      {prepared && approved && <FillCard application={application} />}
      {((prepared && approved) || application.status !== "saved") && (
        <TrackCard application={application} />
      )}
    </div>
  );
}
