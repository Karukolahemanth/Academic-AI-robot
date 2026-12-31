const clock = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata", day: "numeric", month: "short", year: "numeric",
  hour: "numeric", minute: "2-digit", hour12: true,
});

export const displayTime = value => value ? clock.format(new Date(value)) + " IST" : "—";

// HTML datetime-local fields are wall clocks. Do not apply the browser's UTC offset.
export function officeInput(value) {
  if (!value) return "";
  return new Date(new Date(value).getTime() + 330 * 60000).toISOString().slice(0, 16);
}

export const officeInstant = input => input ? new Date(input + ":00+05:30").toISOString() : null;
export const officeDay = () => officeInput(Date.now()).slice(0, 10);
export const isOpen = v => ["Pending", "Approved", "Scheduled"].includes(v.state);
export const isNew = v => v.state === "Pending" && v.status === "Queued";
export const queueOrder = (a, b) => new Date(a.check_in_time) - new Date(b.check_in_time) || a.visit_id - b.visit_id;
export const meetingOrder = (a, b) => new Date(a.scheduled_time) - new Date(b.scheduled_time) || a.visit_id - b.visit_id;

export function dueLabel(task, today) {
  if (task.is_completed) return "Done";
  if (!task.due_date) return "No due date";
  if (task.due_date < today) return "Overdue · " + task.due_date;
  return task.due_date === today ? "Due today" : "Due " + task.due_date;
}

export function departmentStats(students) {
  const grades = students.map(s => s.gpa).filter(Number.isFinite);
  const attendance = students.map(s => s.attendance).filter(Number.isFinite);
  const mean = values => values.reduce((sum, value) => sum + value, 0) / values.length;
  const years = new Map();
  const buckets = [
    { name: "Below 6", color: "#e85d75", value: 0 },
    { name: "6 to <7.5", color: "#d97706", value: 0 },
    { name: "7.5 to <9", color: "#4f46e5", value: 0 },
    { name: "9 and above", color: "#059669", value: 0 },
  ];
  for (const { year, gpa } of students) {
    if (!Number.isFinite(gpa)) continue;
    buckets[gpa < 6 ? 0 : gpa < 7.5 ? 1 : gpa < 9 ? 2 : 3].value++;
    const key = year ? "Year " + year : "Unspecified";
    if (!years.has(key)) years.set(key, []);
    years.get(key).push(gpa);
  }
  return {
    total: students.length,
    avgGPA: grades.length ? mean(grades).toFixed(2) : "—",
    avgAttendance: attendance.length ? mean(attendance).toFixed(1) + "%" : "—",
    gradeCount: grades.length, attendanceCount: attendance.length,
    distribution: buckets,
    byYear: Array.from(years, ([name, values]) => ({ name, avgGPA: Number(mean(values).toFixed(2)) }))
      .sort((a, b) => a.name.localeCompare(b.name, "en", {numeric: true})),
  };
}
