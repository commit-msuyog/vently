import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { api, unwrap } from "../api/client";
import type { Application, DiscoverResult, MatchedJob } from "../api/types";
import { Badge, Card, ErrorBanner, Loading, StatusBadge } from "../components/ui";
import { splitCommas } from "../lib/lists";

type Filters = { eligibleOnly: boolean; applyPreferences: boolean; minScore: string };

function DiscoverPanel() {
  const queryClient = useQueryClient();
  const [query, setQuery] = useState("");
  const [location, setLocation] = useState("");
  const [greenhouse, setGreenhouse] = useState("");
  const [lever, setLever] = useState("");

  const discover = useMutation({
    mutationFn: async (): Promise<DiscoverResult> => {
      const boards = splitCommas(greenhouse);
      const sites = splitCommas(lever);

      return (await unwrap(
        api.POST("/api/v1/jobs/discover", {
          body: {
            query: query.trim(),
            country: "IN",
            location: location.trim() || null,
            // left out = the boards set on the server
            greenhouse_boards: boards.length ? boards : undefined,
            lever_sites: sites.length ? sites : undefined,
          },
        }),
      )) as DiscoverResult;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["matched"] }),
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    discover.mutate();
  }

  const result = discover.data;
  const errors = { ...result?.source_errors, ...result?.analysis_errors };

  return (
    <Card>
      <h2>Find new jobs</h2>
      <form onSubmit={onSubmit} className="stack-sm">
        <div className="grid-2">
          <div className="field">
            <label>
              Search
              <input
                required
                value={query}
                placeholder="e.g. machine learning intern"
                onChange={(event) => setQuery(event.target.value)}
              />
            </label>
          </div>
          <div className="field">
            <label>
              Location (optional)
              <input value={location} onChange={(event) => setLocation(event.target.value)} />
            </label>
          </div>
          <div className="field">
            <label>
              Greenhouse boards (optional)
              <input
                value={greenhouse}
                placeholder="company-token, other-token"
                onChange={(event) => setGreenhouse(event.target.value)}
              />
            </label>
          </div>
          <div className="field">
            <label>
              Lever sites (optional)
              <input
                value={lever}
                placeholder="company-name, other-name"
                onChange={(event) => setLever(event.target.value)}
              />
            </label>
          </div>
        </div>
        <span className="hint">
          Boards are the company names in boards.greenhouse.io/&lt;name&gt; and
          jobs.lever.co/&lt;name&gt;. Leave them empty to use the ones set on the server.
        </span>
        <div className="actions">
          <button type="submit" className="primary" disabled={discover.isPending}>
            {discover.isPending ? "Searching…" : "Search"}
          </button>
          {discover.isPending && (
            <span className="muted">New jobs are analysed one by one, this can take a minute.</span>
          )}
        </div>
      </form>
      <ErrorBanner error={discover.error} />
      {result && (
        <div className="banner banner-info">
          <strong>{result.saved_count ?? 0} new jobs saved.</strong>
          {result.sources && (
            <ul className="plain">
              {Object.entries(result.sources).map(([name, count]) => (
                <li key={name}>
                  {name}: {count} found
                </li>
              ))}
            </ul>
          )}
          {Object.keys(errors).length > 0 && (
            <ul className="plain errors">
              {Object.entries(errors).map(([name, message]) => (
                <li key={name}>
                  {name}: {message}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </Card>
  );
}

function ScoreBars({ job }: { job: MatchedJob }) {
  const breakdown = job.score_breakdown;

  if (!breakdown) return null;

  const rows: [string, number | null | undefined][] = [
    ["Skills", breakdown.skills],
    ["Experience", breakdown.experience],
    ["Role", breakdown.role],
    ["Location", breakdown.location],
  ];

  return (
    <dl className="bars">
      {rows.map(([label, value]) => (
        <div key={label} className="bar-row">
          <dt>{label}</dt>
          <dd>
            <span className="bar">
              <span className="bar-fill" style={{ width: `${value ?? 0}%` }} />
            </span>
            <span className="bar-value">{value == null ? "–" : Math.round(value)}</span>
          </dd>
        </div>
      ))}
    </dl>
  );
}

function JobCard({ job, application }: { job: MatchedJob; application?: Application }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const open = (id: number) => {
    queryClient.invalidateQueries({ queryKey: ["applications"] });
    navigate(`/applications/${id}`);
  };

  const save = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/applications/{job_id}", {
          params: { path: { job_id: job.job_id } },
          body: {},
        }),
      ),
    onSuccess: (created) => open(created.id),
  });

  const prepare = useMutation({
    mutationFn: (mode: boolean | "automatic") =>
      unwrap(
        api.POST("/api/v1/applications/{job_id}/prepare", {
          params: { path: { job_id: job.job_id } },
          body: { force: mode === true, auto_fill: mode === "automatic" },
        }),
      ),
    onSuccess: (started) => open(started.id),
  });

  const error = save.error ?? prepare.error;
  const canForce = prepare.error?.message.includes("force=true");
  const busy = save.isPending || prepare.isPending;
  const score = job.match_score;

  return (
    <li className="card job">
      <div className="job-head">
        <div>
          <h3>
            <a href={job.job_url} target="_blank" rel="noopener noreferrer">
              {job.title}
            </a>
          </h3>
          <p className="muted">
            {job.company}
            {job.location ? ` · ${job.location}` : ""}
          </p>
        </div>
        <div className="score" title={score == null ? "No analysis yet" : undefined}>
          {score == null ? (
            <span className="muted">Not analysed</span>
          ) : (
            <>
              <strong>{Math.round(score)}</strong>
              <span className="muted">/100</span>
            </>
          )}
          {score != null && (job.score_confidence ?? 1) < 1 && (
            <span className="hint">some details missing</span>
          )}
        </div>
      </div>

      <div className="badges">
        {job.eligible ? <Badge tone="good">Eligible</Badge> : <Badge tone="bad">Not eligible</Badge>}
        {!job.matches_preferences && <Badge tone="warn">Outside your preferences</Badge>}
      </div>

      {job.ineligible_reasons.length > 0 && (
        <ul className="reasons bad">
          {job.ineligible_reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}
      {job.eligibility_warnings.length > 0 && (
        <ul className="reasons info">
          {job.eligibility_warnings.map((warning) => (
            <li key={warning}>
              {warning} <Link to="/profile">Open profile</Link>
            </li>
          ))}
        </ul>
      )}
      {job.preference_reasons.length > 0 && (
        <ul className="reasons warn">
          {job.preference_reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}

      <ScoreBars job={job} />

      {(job.matched_required_skills.length > 0 || job.missing_required_skills.length > 0) && (
        <ul className="chips">
          {job.matched_required_skills.map((skill) => (
            <li key={`m-${skill}`} className="chip chip-good">
              {skill}
            </li>
          ))}
          {job.missing_required_skills.map((skill) => (
            <li key={`x-${skill}`} className="chip chip-bad" title="Required, not on your profile">
              {skill}
            </li>
          ))}
        </ul>
      )}

      <ErrorBanner error={error} />

      <div className="actions">
        {application ? (
          <>
            <Link className="button primary" to={`/applications/${application.id}`}>
              Open application
            </Link>
            <StatusBadge value={application.status} />
          </>
        ) : (
          <>
            {job.eligible && job.matches_preferences && job.analysis_available && (
              <button type="button" className="primary" disabled={busy}
                onClick={() => prepare.mutate("automatic")}>
                Approve generated letter & autofill
              </button>
            )}
            <button type="button" disabled={busy} onClick={() => prepare.mutate(false)}>
              {prepare.isPending ? "Starting…" : "Prepare application"}
            </button>
            <button type="button" disabled={busy} onClick={() => save.mutate()}>
              Save for later
            </button>
            {canForce && (
              <button type="button" className="danger" disabled={busy} onClick={() => prepare.mutate(true)}>
                Prepare anyway
              </button>
            )}
          </>
        )}
      </div>
    </li>
  );
}

export default function Jobs() {
  const [filters, setFilters] = useState<Filters>({
    eligibleOnly: true,
    applyPreferences: true,
    minScore: "",
  });

  const minScore = filters.minScore.trim() === "" ? undefined : Number(filters.minScore);
  const minScoreValid = minScore === undefined || (minScore >= 0 && minScore <= 100);

  const matched = useQuery({
    queryKey: ["matched", filters],
    enabled: minScoreValid,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/jobs/matched", {
          params: {
            query: {
              eligible_only: filters.eligibleOnly,
              apply_preferences: filters.applyPreferences,
              min_score: minScore,
            },
          },
        }),
      ),
  });

  const applications = useQuery({
    queryKey: ["applications"],
    queryFn: () => unwrap(api.GET("/api/v1/applications/")),
  });

  const byJob = new Map<number, Application>(
    (applications.data ?? []).map((application) => [application.job_id, application]),
  );

  return (
    <div className="stack">
      <h1>Jobs</h1>
      <DiscoverPanel />

      <Card>
        <h2>Matches</h2>
        <p className="muted">Autofill shares your profile, latest résumé and generated letter with the
          application site. Choose Prepare to review first. You submit the application yourself.</p>
        <div className="filters">
          <label className="check">
            <input
              type="checkbox"
              checked={filters.eligibleOnly}
              onChange={(event) => setFilters({ ...filters, eligibleOnly: event.target.checked })}
            />
            Only jobs I am eligible for
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={filters.applyPreferences}
              onChange={(event) =>
                setFilters({ ...filters, applyPreferences: event.target.checked })
              }
            />
            Match my preferences
          </label>
          <label className="check">
            Minimum score
            <input
              className="narrow"
              inputMode="numeric"
              value={filters.minScore}
              placeholder="0-100"
              onChange={(event) => setFilters({ ...filters, minScore: event.target.value })}
            />
          </label>
        </div>
        {!minScoreValid && (
          <p className="banner banner-error">Minimum score must be between 0 and 100.</p>
        )}
      </Card>

      {matched.isLoading && <Loading text="Loading matches…" />}
      <ErrorBanner error={matched.error} />
      {matched.data && matched.data.length === 0 && (
        <p className="empty">
          No matches with these filters. Try relaxing them, check your <Link to="/profile">profile</Link> first, then search for
          jobs above.
        </p>
      )}
      <ul className="list-cards">
        {matched.data?.map((job) => (
          <JobCard key={job.job_id} job={job} application={byJob.get(job.job_id)} />
        ))}
      </ul>
    </div>
  );
}
