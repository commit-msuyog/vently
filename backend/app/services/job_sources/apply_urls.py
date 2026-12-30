from urllib.parse import urlsplit


def default_application_url(source_platform: str | None, job_url: str) -> str:
    parts = urlsplit(job_url)
    path = parts.path.rstrip("/")
    if (source_platform == "Lever" or parts.hostname in {"jobs.lever.co", "jobs.eu.lever.co"}
            or (parts.hostname == "apply.workable.com" and "/j/" in path)):
        if not path.endswith("/apply"):
            return parts._replace(path=path + "/apply").geturl()
    return job_url
