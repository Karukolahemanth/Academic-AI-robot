import test from "node:test";
import assert from "node:assert/strict";
import { departmentStats, dueLabel, isNew, isOpen, meetingOrder, officeInput, officeInstant, queueOrder } from "../src/office.js";

test("office clock crosses midnight in IST and round trips without a browser offset", () => {
  const instant = "2030-01-01T18:30:00.000Z";
  assert.equal(officeInput(instant), "2030-01-02T00:00");
  assert.equal(officeInstant(officeInput(instant)), instant);
  assert.equal(officeInput("2030-01-02T00:00:00+05:30"), "2030-01-02T00:00");
  assert.equal(officeInstant(""), null);
});

test("acknowledged requests keep their position and only waiting requests can be new", () => {
  const a = { visit_id: 2, state: "Pending", status: "Queued", check_in_time: "2030-01-01T08:00:00Z" };
  const b = { ...a, visit_id: 1, status: "Pending" };
  assert.ok(isNew(a));
  assert.ok(!isNew(b));
  assert.ok(!isNew({ ...a, state: "Rejected" }));
  assert.deepEqual([a, b].sort(queueOrder), [b, a]);
  const meetings = [
    { ...a, state: "Scheduled", scheduled_time: "2030-01-01T09:00:00Z" },
    { ...b, state: "Approved", scheduled_time: "2030-01-01T14:00:00+05:30" },
  ];
  assert.deepEqual(meetings.sort(meetingOrder).map(v => v.visit_id), [1, 2]);
  assert.ok([...meetings, b].every(isOpen));
  for (const state of ["Rejected", "Cancelled", "Completed"]) assert.ok(!isOpen({state}));
});

test("completed tasks suppress due reminders", () => {
  const date = "2030-01-02";
  assert.equal(dueLabel({ due_date: date }, date), "Due today");
  assert.match(dueLabel({ due_date: "2030-01-01" }, date), /Overdue/);
  assert.equal(dueLabel({ is_completed: true, due_date: "2030-01-01" }, date), "Done");
  assert.equal(dueLabel({}, date), "No due date");
});

test("department averages include zero and have independent denominators", () => {
  const stats = departmentStats([
    { year: 1, gpa: 0, attendance: null }, { year: 1, gpa: 6, attendance: 0 },
    { year: 2, gpa: 7.5, attendance: 95 }, { year: 3, gpa: 9 }, { year: 1, gpa: null },
  ]);
  assert.equal(stats.total, 5);
  assert.equal(stats.gradeCount, 4);
  assert.equal(stats.attendanceCount, 2);
  assert.equal(stats.avgGPA, "5.63");
  assert.equal(stats.avgAttendance, "47.5%");
  assert.deepEqual(stats.distribution.map(bucket => bucket.value), [1, 1, 1, 1]);
  assert.equal(stats.byYear[0].avgGPA, 3);
  assert.equal(departmentStats([]).avgGPA, "—");
  assert.equal(departmentStats([{}]).avgAttendance, "—");
});
