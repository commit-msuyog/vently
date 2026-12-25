import type { Profile } from "../api/types";
import { toBody, toForm } from "./Profile";

const profile = {
  id: 1,
  user_id: 1,
  phone: "9876543210",
  location: "Delhi",
  summary: null,
  linkedin_url: "https://linkedin.com/in/me",
  github_url: null,
  portfolio_url: null,
  graduation_year: 2027,
  desired_roles: ["AI Intern"],
  preferred_locations: ["Delhi"],
  preferred_employment_types: ["internship"],
  skills: ["python"],
  experience: [
    {
      company: "Acme",
      job_title: "Intern",
      experience_type: "internship",
      start_date: "2026-06-01",
      end_date: null,
    },
  ],
  education: [],
} as unknown as Profile;

it("turns a profile into form text", () => {
  const form = toForm(profile);

  expect(form.graduation_year).toBe("2027");
  expect(form.summary).toBe("");
  expect(form.github_url).toBe("");
  expect(form.experience[0].start_date).toBe("2026-06-01");
  expect(form.experience[0].end_date).toBe("");
});

it("starts empty without a profile", () => {
  const form = toForm(null);

  expect(form.skills).toEqual([]);
  expect(form.experience).toEqual([]);
  expect(form.graduation_year).toBe("");
});

it("sends blank text as null so it can be cleared", () => {
  const body = toBody({ ...toForm(profile), phone: "  ", linkedin_url: "", graduation_year: "" });

  expect(body.phone).toBeNull();
  expect(body.linkedin_url).toBeNull();
  expect(body.graduation_year).toBeNull();
  expect(body.location).toBe("Delhi");
});

it("sends the graduation year as a number", () => {
  expect(toBody(toForm(profile)).graduation_year).toBe(2027);
});

it("drops experience rows without a title and trims the rest", () => {
  const form = toForm(profile);
  form.experience.push({ ...form.experience[0], job_title: "   ", company: "Ghost" });
  form.experience[0].job_title = "  Intern ";

  const body = toBody(form);

  expect(body.experience).toHaveLength(1);
  expect(body.experience?.[0]).toMatchObject({
    job_title: "Intern",
    company: "Acme",
    start_date: "2026-06-01",
    end_date: null,
  });
});

it("keeps lists as lists", () => {
  const body = toBody(toForm(profile));

  expect(body.desired_roles).toEqual(["AI Intern"]);
  expect(body.preferred_employment_types).toEqual(["internship"]);
  expect(body.skills).toEqual(["python"]);
});
