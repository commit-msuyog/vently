import { cleanList, splitCommas } from "./lists";

it("trims, drops empty items and repeats", () => {
  expect(cleanList([" AI Intern ", "", "ai intern", "Data Scientist"])).toEqual([
    "AI Intern",
    "Data Scientist",
  ]);
});

it("splits comma separated text", () => {
  expect(splitCommas("acme, beta ,, acme")).toEqual(["acme", "beta"]);
  expect(splitCommas("")).toEqual([]);
});
