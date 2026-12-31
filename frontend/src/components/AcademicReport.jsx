import { createPortal } from "react-dom";
import { displayTime } from "../office";

function Records({ title, columns, rows }) {
  return (
    <section className="report-section space-y-2">
      <h4 className="font-semibold text-sm">{title}</h4>
      {rows?.length ? <div className="overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 dark:bg-slate-800"><tr>
            {Object.entries(columns).map(([field, name]) => <th key={field} scope="col" className="p-2">{name}</th>)}
          </tr></thead>
          <tbody>{rows.map((row, i) => <tr key={i} className="border-b dark:border-slate-700">
            {Object.keys(columns).map(field => <td key={field} className="p-2">
              {field === "date" ? row.date?.slice(0, 10) ?? "—" : row[field] ?? "—"}
            </td>)}
          </tr>)}</tbody>
        </table>
      </div> : <p className="text-sm text-slate-500">No records available.</p>}
    </section>
  );
}

export default function AcademicReport({ details: s, audience = "HOD", semester = "", showActivities = false }) {
  const activities = <Records title="Activities and achievements" rows={s.extracurriculars}
    columns={{date: "Date", activity_name: "Activity", achievement_level: "Level", description: "Description"}}/>;
  const tables = (
    <div className="space-y-5">
      <Records title="Semester results" rows={s.student_semester_summaries}
        columns={{semester: "Semester", credits: "Credits earned", sgpa: "SGPA", cgpa: "CGPA"}}/>
      <Records title="Subject results" rows={s.academic_scores}
        columns={{academic_year: "Year", semester: "Sem", subject_code: "Code", subject_name: "Subject",
          credits: "Credits", internal_marks: "Internal", external_marks: "External", grade_points: "Grade points"}}/>
      <Records title="Midterm examinations" rows={s.midterms}
        columns={{semester: "Sem", subject: "Subject", test: "Midterm", marks: "Marks"}}/>
      <Records title="Laboratory examinations" rows={s.labs}
        columns={{semester: "Sem", lab: "Laboratory", internal: "Internal", external: "External"}}/>
      <Records title="Attendance" rows={s.attendance_records}
        columns={{semester: "Sem", month: "Month", percentage: "Attendance (%)"}}/>
    </div>
  );
  return <>
    {tables}
    {showActivities && activities}
    {createPortal(
      <article className="academic-report hidden">
        <header>
          <p>AcademicFlow AI · Confidential · {audience} review</p>
          <h1>Student academic report</h1>
          <h2>{s.full_name} · {s.roll_number}</h2>
          <p>{s.department || "—"} · Year {s.year_group || "—"} · Section {s.section || "—"} · Proctor {s.proctor || "—"}</p>
          <p>{semester ? "Semester " + semester : "All semesters"} · CGPA {s.gpa?.toFixed(2) ?? "—"} · Latest attendance {s.attendance_percentage == null ? "—" : s.attendance_percentage + "%"}</p>
          {showActivities && <p>Activities cover the full academic record.</p>}
          <p>Prepared {displayTime(Date.now())} · A dash indicates missing data.</p>
        </header>
        {tables}
        {activities}
      </article>, document.body
    )}
  </>;
}
