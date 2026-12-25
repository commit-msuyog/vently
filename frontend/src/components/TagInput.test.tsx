import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";

import TagInput from "./TagInput";

function Harness({ start = [] as string[] }) {
  const [values, setValues] = useState(start);

  return <TagInput label="Skills" values={values} onChange={setValues} />;
}

it("adds a tag on Enter and on comma", async () => {
  const user = userEvent.setup();
  render(<Harness />);

  await user.type(screen.getByLabelText("Skills"), "Python{Enter}SQL,");

  expect(screen.getByText("Python")).toBeInTheDocument();
  expect(screen.getByText("SQL")).toBeInTheDocument();
});

it("ignores repeats and blanks", async () => {
  const user = userEvent.setup();
  render(<Harness start={["Python"]} />);

  await user.type(screen.getByLabelText("Skills"), "python{Enter}   {Enter}");

  expect(screen.getAllByRole("listitem")).toHaveLength(1);
});

it("removes a tag with its button", async () => {
  const user = userEvent.setup();
  render(<Harness start={["Python", "SQL"]} />);

  await user.click(screen.getByRole("button", { name: "Remove Python" }));

  expect(screen.queryByText("Python")).not.toBeInTheDocument();
  expect(screen.getByText("SQL")).toBeInTheDocument();
});

it("removes the last tag with Backspace on an empty box", async () => {
  const user = userEvent.setup();
  render(<Harness start={["Python", "SQL"]} />);

  await user.type(screen.getByLabelText("Skills"), "{Backspace}");

  expect(screen.queryByText("SQL")).not.toBeInTheDocument();
  expect(screen.getByText("Python")).toBeInTheDocument();
});

it("adds what is typed when the box loses focus", async () => {
  const user = userEvent.setup();
  render(<Harness />);

  await user.type(screen.getByLabelText("Skills"), "Rust");
  await user.tab();

  expect(screen.getByText("Rust")).toBeInTheDocument();
});
