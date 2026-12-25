import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";

import { api, unwrap } from "../api/client";
import { APPLICATION_STATUSES, type ApplicationStatus } from "../api/types";
import { Card, ErrorBanner, Loading, StatusBadge } from "../components/ui";
import { prettyStatus, progressOf } from "../lib/applications";

export default function Applications() {
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<ApplicationStatus | "all">("all");

  const applications = useQuery({
    queryKey: ["applications"],
    queryFn: () => unwrap(api.GET("/api/v1/applications/")),
  });

  const setStatus = useMutation({
    mutationFn: ({ id, status }: { id: number; status: ApplicationStatus }) =>
      unwrap(
        api.PATCH("/api/v1/applications/{application_id}/status", {
          params: { path: { application_id: id } },
          body: { status },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["applications"] }),
  });

  const all = applications.data ?? [];
  const shown = filter === "all" ? all : all.filter((item) => item.status === filter);

  const count = (status: ApplicationStatus) => all.filter((item) => item.status === status).length;

  return (
    <div className="stack">
      <h1>Applications</h1>
      {applications.isLoading && <Loading />}
      <ErrorBanner error={applications.error ?? setStatus.error} />

      <div className="tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={filter === "all"}
          className={filter === "all" ? "tab active" : "tab"}
          onClick={() => setFilter("all")}
        >
          All ({all.length})
        </button>
        {APPLICATION_STATUSES.map((status) => (
          <button
            key={status}
            type="button"
            role="tab"
            aria-selected={filter === status}
            className={filter === status ? "tab active" : "tab"}
            onClick={() => setFilter(status)}
          >
            {prettyStatus(status)} ({count(status)})
          </button>
        ))}
      </div>

      {applications.data && shown.length === 0 && (
        <p className="empty">
          {all.length === 0 ? (
            <>
              Nothing here yet. Pick a job on the <Link to="/jobs">Jobs</Link> page.
            </>
          ) : (
            "No applications with this status."
          )}
        </p>
      )}

      {shown.length > 0 && (
        <Card>
          <table className="table">
            <thead>
              <tr>
                <th>Job</th>
                <th>Score</th>
                <th>Progress</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((application) => (
                <tr key={application.id}>
                  <td>
                    <Link to={`/applications/${application.id}`}>
                      {application.job?.title ?? `Job ${application.job_id}`}
                    </Link>
                    <div className="muted">{application.job?.company}</div>
                  </td>
                  <td>
                    {application.match_score == null ? "–" : Math.round(application.match_score)}
                  </td>
                  <td>
                    <StatusBadge value={progressOf(application)} />
                  </td>
                  <td>
                    <select
                      aria-label={`Status for ${application.job?.title ?? application.job_id}`}
                      value={application.status}
                      disabled={setStatus.isPending}
                      onChange={(event) =>
                        setStatus.mutate({
                          id: application.id,
                          status: event.target.value as ApplicationStatus,
                        })
                      }
                    >
                      {APPLICATION_STATUSES.map((status) => (
                        <option key={status} value={status}>
                          {prettyStatus(status)}
                        </option>
                      ))}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
