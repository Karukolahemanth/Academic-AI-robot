export const metricNames = { attendance: "Attendance", sgpa: "SGPA", cgpa: "CGPA" };
export const metricText = (key, value) => !Number.isFinite(value) ? "—"
  : key === "attendance" ? value + "%" : value.toFixed(2);

export function filterRoster(rows, { term = "", group = "", section = "", reason = "", order = "" }) {
  const search = term.toLowerCase().trim();
  const result = rows.filter(s => {
    if (group && s.year_group !== group) return false;
    if (section && s.section !== section) return false;
    if (reason === "any" && !s.follow_up.length) return false;
    if (reason === "missing" && Object.keys(metricNames).every(k => Number.isFinite(s[k]))) return false;
    if (metricNames[reason] && !s.follow_up.includes(reason)) return false;
    return [s.roll_number, s.full_name, s.department].some(v => v?.toLowerCase().includes(search));
  });
  if (metricNames[order]) result.sort((a, b) => (a[order] ?? Infinity) - (b[order] ?? Infinity));
  if (order === "name") result.sort((a, b) => a.full_name.localeCompare(b.full_name));
  return result;
}

export function distribution(rows, key) {
  const buckets = [0, 0, 0, 0];
  for (const row of rows) {
    const score = row[key];
    if (Number.isFinite(score)) buckets[score < 6 ? 0 : score < 7.5 ? 1 : score < 9 ? 2 : 3]++;
  }
  return buckets;
}

const histories = ["student_semester_summaries", "academic_scores", "attendance_records", "midterms", "labs"];

export function semesters(details) {
  const values = histories.flatMap(key => details[key].map(row => row.semester)).filter(Number.isInteger);
  return [...new Set(values)].sort((a, b) => b - a);
}

// Attendance arrives newest first. Semester summaries arrive in ascending order.
export function reportFor(details, semester) {
  const report = {
    full_name: details.full_name, roll_number: details.roll_number, department: details.department,
    year_group: details.year_group, section: details.section, proctor: details.proctor,
    extracurriculars: details.extracurriculars,
  };
  for (const key of histories) {
    report[key] = semester ? details[key].filter(row => row.semester === Number(semester)) : details[key];
  }
  const latest = report.student_semester_summaries.at(-1);
  report.gpa = latest?.cgpa ?? null;
  report.sgpa = latest?.sgpa ?? null;
  report.attendance_percentage = report.attendance_records[0]?.percentage ?? null;
  return report;
}

export const contactFields = [
  ["phone_number", "Student mobile", "tel", "phone"],
  ["college_email", "College email", "email", "email"],
  ["personal_email", "Personal email", "email"],
  ["father_name", "Father’s name"], ["father_phone", "Father’s mobile", "tel"],
  ["mother_name", "Mother’s name"], ["mother_phone", "Mother’s mobile", "tel"],
  ["address", "Address", "textarea"],
];

export const contactDraft = record => Object.fromEntries(
  contactFields.map(([name, , , field]) => [name, record[field || name] ?? ""])
);

export function contactChanges(original, draft) {
  return Object.fromEntries(Object.keys(original)
    .filter(key => original[key] !== draft[key])
    .map(key => [key, draft[key].trim() || null]));
}
