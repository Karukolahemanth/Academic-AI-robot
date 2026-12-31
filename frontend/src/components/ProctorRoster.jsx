import { useState } from "react";
import { FileText, Phone, RefreshCw, Search } from "lucide-react";
import { filterRoster, metricNames, metricText } from "../proctor";
import ProctorStudent from "./ProctorStudent";

export function RecordStatus({ error, retry }) {
  return <div role={error ? "alert" : "status"} className="p-6 text-sm">
    {error || "Loading student records…"}
    {error && <button onClick={retry} className="ml-3 underline">Retry</button>}
  </div>;
}

export function ReviewPanel({ selection, onClose, refresh }) {
  return <ProctorStudent studentId={selection.id} initialTab={selection.tab || "Academic record"}
    onClose={() => { onClose(); refresh(); }}/>;
}

const control = "px-3 py-2.5 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800";

export function ProctorRoster({ students, thresholds, onSelect, refresh, reports = false }) {
  const [filters, setFilters] = useState({});
  const rows = filterRoster(students, filters);
  const bind = key => ({ value: filters[key] || "",
    onChange: e => setFilters({ ...filters, [key]: e.target.value }) });
  const options = key => [...new Set(students.map(s => s[key]).filter(Boolean))]
    .sort((a,b) => a.localeCompare(b, "en", { numeric: true }));
  const open = (student, tab) => onSelect({id: student.student_id, tab});

  return <section className="neu-raised overflow-hidden">
    <header className="p-4 sm:p-5 space-y-4">
      <div className="flex items-center gap-3">
        <h2 className="font-bold">{reports ? "Individual academic reports" : "Assigned students"}</h2>
        <span className="text-xs text-slate-500 dark:text-slate-400">{rows.length} of {students.length}</span>
        <button className="ml-auto p-2 rounded-lg hover:bg-teal-500/10" onClick={refresh}
          aria-label="Refresh students"><RefreshCw size={16}/></button>
      </div>
      {reports && <p className="text-sm text-slate-500 dark:text-slate-400">
        Choose a student, then select all semesters or one semester to print or save as PDF.
      </p>}
      <div className="flex gap-2 flex-wrap">
        <label className={control + " flex items-center gap-2 grow w-full md:w-auto"}>
          <Search size={16}/><input type="search" aria-label="Search students" placeholder="Name, roll no. or department"
            className="bg-transparent w-full min-w-36" {...bind("term")}/>
        </label>
        <select className={control} aria-label="Year" {...bind("group")}>
          <option value="">All years</option>
          {options("year_group").map(v => <option value={v} key={v}>Year {v}</option>)}
        </select>
        <select className={control} aria-label="Section" {...bind("section")}>
          <option value="">All sections</option>
          {options("section").map(v => <option value={v} key={v}>Section {v}</option>)}
        </select>
        <select className={control} aria-label="Follow-up filter" {...bind("reason")}>
          <option value="">All records</option>
          <option value="any">Needs follow-up</option>
          {Object.entries(metricNames).map(([key, label]) =>
            <option value={key} key={key}>{label} below {thresholds[key]}{key === "attendance" ? "%" : ""}</option>)}
          <option value="missing">Missing data</option>
        </select>
        <select className={control} aria-label="Sort students" {...bind("order")}>
          <option value="">Roll number</option>
          <option value="name">Name</option>
          {Object.entries(metricNames).map(([key, label]) =>
            <option key={key} value={key}>Lowest {key === "attendance" ? "attendance" : label}</option>)}
        </select>
        {Object.values(filters).some(Boolean) && <button className="text-sm text-teal-700 dark:text-teal-300 px-2"
          onClick={() => setFilters({})}>Reset</button>}
      </div>
    </header>

    {rows.length ? <div className="overflow-x-auto">
      <table className="block md:table w-full text-sm text-left md:whitespace-nowrap">
        <thead className="hidden md:table-header-group bg-slate-50 dark:bg-slate-800 text-xs text-slate-600 dark:text-slate-300">
          <tr>{["Student", "Year & section", "Attendance", "SGPA", "CGPA", "Actions"].map(label =>
            <th key={label} scope="col" className="px-4 py-3">{label}</th>)}</tr>
        </thead>
        <tbody className="block md:table-row-group divide-y divide-slate-100 dark:divide-slate-800">
          {rows.map(s => <tr key={s.student_id} className="grid grid-cols-3 md:table-row gap-y-3 p-4 md:p-0 hover:bg-teal-500/5">
            <td className="col-span-2 break-words md:p-4">
              <button className="text-left font-semibold text-teal-700 dark:text-teal-300 hover:underline"
                onClick={() => open(s)}>{s.full_name}</button>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{s.roll_number} · {s.department || "—"}</p>
            </td>
            <td className="text-right md:text-left md:p-4"><span className="block text-xs text-slate-500 md:hidden">Year · Section</span>{s.year_group || "—"} · {s.section || "—"}</td>
            {Object.keys(metricNames).map(key => {
              const semester = key === "attendance" ? s.attendance_semester : s.semester;
              const period = [semester != null && "Sem " + semester, key === "attendance" && s.attendance_month]
                .filter(Boolean).join(" · ");
              return <td key={key} className="md:p-4 tabular-nums">
                <p className="text-xs text-slate-500 dark:text-slate-400 md:hidden">{metricNames[key]}</p>
                <span className={s.follow_up.includes(key) ? "font-bold text-amber-800 dark:text-amber-300" : "font-semibold"}>
                  {metricText(key, s[key])}{s.follow_up.includes(key) && <span aria-label="Below threshold"> ↓</span>}
                </span>
                {period && <p className="text-xs text-slate-500 dark:text-slate-400">{period}</p>}
              </td>;
            })}
            <td className="col-span-3 md:px-4"><div className="flex gap-2 items-center justify-end md:justify-start">
              {!reports && <button aria-label={"Contacts for " + s.full_name} onClick={() => open(s, "Contacts")}
                className="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 flex text-xs gap-2"><Phone size={16}/><span className="md:hidden">Contacts</span></button>}
              <button className="flex gap-2 items-center text-xs font-semibold rounded-lg bg-teal-50 text-teal-800 dark:bg-teal-900 dark:text-teal-100 px-3 py-2"
                aria-label={"Report for " + s.full_name} onClick={() => open(s)}><FileText size={15}/>Report</button>
            </div></td>
          </tr>)}
        </tbody>
      </table>
    </div> : <p className="p-6 text-center text-sm">{students.length ? "No matching records." : "No students assigned yet."}</p>}
  </section>;
}
