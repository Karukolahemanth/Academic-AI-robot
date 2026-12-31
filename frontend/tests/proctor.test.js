import test from "node:test";
import assert from "node:assert/strict";
import { contactChanges, contactDraft, distribution, filterRoster, metricText, reportFor, semesters } from "../src/proctor.js";

const students = [
  {full_name:"First", roll_number:"A", year_group:"2", section:"B", cgpa:8, sgpa:6, attendance:75, follow_up:[]},
  {full_name:"Second", roll_number:"B", cgpa:0, attendance:70, sgpa:9, follow_up:["attendance", "cgpa"]},
  {full_name:"Third", roll_number:"C", cgpa:null, sgpa:7.5, attendance:null, follow_up:[]},
];

test("filter and sort combine, keep zeros and do not mutate the roster", () => {
  assert.deepEqual(filterRoster(students,{term:"fIR",group:"2",section:"B"}), [students[0]]);
  assert.deepEqual(filterRoster(students,{reason:"any"}), [students[1]]);
  assert.deepEqual(filterRoster(students,{reason:"attendance"}), [students[1]]);
  assert.deepEqual(filterRoster(students,{reason:"missing"}), [students[2]]);
  assert.deepEqual(filterRoster(students,{order:"cgpa"}).map(s => s.roll_number), ["B","A","C"]);
  assert.equal(students[0].roll_number, "A");
});

test("distribution and formatting distinguish missing values and independent GPAs", () => {
  assert.deepEqual(distribution(students, "cgpa"), [1,0,1,0]);
  assert.deepEqual(distribution(students, "sgpa"), [0,1,1,1]);
  assert.equal(metricText("attendance", 0), "0%");
  assert.equal(metricText("cgpa", 0), "0.00");
  assert.equal(metricText("cgpa", null), "—");
});

test("semester reports select matching records and omit contacts and private notes", () => {
  const details = {
    full_name:"Test", phone:"excluded", observations:[{observation:"excluded"}], address:"excluded",
    academic_scores:[{semester:1, external_marks:0}, {semester:2}, {semester:null}],
    attendance_records:[{semester:2,percentage:81}, {semester:1,percentage:0}],
    student_semester_summaries:[{semester:1,sgpa:0,cgpa:3},{semester:2,sgpa:8,cgpa:6}],
    midterms:[{semester:4,marks:70}],labs:[{semester:2}],extracurriculars:[{activity_name:"Test"}],
  };
  assert.deepEqual(semesters(details), [4,2,1]);
  const report = reportFor(details,"1");
  assert.equal(report.academic_scores[0].external_marks, 0);
  assert.equal(report.academic_scores.length, 1);
  assert.equal(report.attendance_percentage, 0);
  assert.equal(report.sgpa, 0);
  assert.equal(report.gpa, 3);
  assert.deepEqual(report.labs, []);
  assert.equal(reportFor(details,"4").gpa, null);
  assert.equal(reportFor(details,"").academic_scores.length, 3);
  assert.ok(!JSON.stringify(report).includes("excluded"));
});

test("edits send only changed contact fields and explicit clears", () => {
  const current = contactDraft({ phone: "0000000000", mother_name:"Test", email:"test@example.org" });
  const update = contactChanges(current, {...current,phone_number:" 1111111111 ",mother_name:"",student_id:7});
  assert.deepEqual(update, {phone_number:"1111111111",mother_name:null});
});
