import { createElement, useState } from "react";
import { Users, CalendarCheck, GraduationCap, ClipboardList, ArrowUpRight } from "lucide-react";
import { distribution, metricNames } from "../proctor";
import { useProctorData } from "../useProctorData";
import { ProctorRoster, RecordStatus, ReviewPanel } from "./ProctorRoster";

function Performance({ students }) {
  const semester = distribution(students, "sgpa");
  const cumulative = distribution(students, "cgpa");
  const max = Math.max(1, ...semester, ...cumulative);
  return <section className="neu-raised p-5 sm:p-6">
    <div className="flex items-center gap-3 flex-wrap justify-between mb-5">
      <h2 className="font-bold">Grade distribution</h2>
      <div className="flex gap-3 text-xs font-medium">
        <span><span className="inline-block w-2.5 h-2.5 rounded-sm mr-1 bg-teal-600"/>SGPA</span>
        <span><span className="inline-block w-2.5 h-2.5 rounded-sm mr-1 bg-indigo-500"/>CGPA</span>
      </div>
    </div>
    {[...semester, ...cumulative].every(v => v === 0) ?
      <p className="text-sm text-slate-500">No semester grades recorded.</p> :
      <div className="space-y-3">
        {["Below 6", "6 to <7.5", "7.5 to <9", "9 and above"].map((name, i) =>
          <div key={name} className="grid items-center grid-cols-[6rem_1fr] text-xs font-semibold">
            {name}
            <div>{[semester, cumulative].map((values, j) =>
              <div key={j} className="flex items-center gap-3" aria-label={(j ? "CGPA" : "SGPA") + " " + values[i]}>
                <div className="flex-1 bg-slate-100 dark:bg-slate-700 rounded-full">
                  <div className={"h-2 rounded-full " + (j ? "bg-indigo-500" : "bg-teal-600")}
                    style={{width: values[i] / max * 100 + "%"}}/>
                </div>
                <span className="tabular-nums w-6 text-right">{values[i]}</span>
              </div>)}</div>
          </div>)}
      </div>}
    <p className="text-xs mt-4 text-slate-500 dark:text-slate-400">Student counts by latest recorded semester. Missing grades are excluded.</p>
  </section>;
}

export default function ProctorDashboard() {
  const { data, error, refresh } = useProctorData("/dashboard");
  const [selection, setSelection] = useState(null);
  if (!data) return <RecordStatus error={error} retry={refresh}/>;
  const { students, totalStudents, coverage, thresholds, followUpCount } = data;
  const cards = [
    ["Assigned students", totalStudents, "Your current roster", Users, "text-teal-700 dark:text-teal-300"],
    ["Avg. attendance", data.avgAttendance == null ? "—" : data.avgAttendance + "%", "attendance", CalendarCheck, "text-indigo-600 dark:text-indigo-300"],
    ["Avg. SGPA", data.avgSGPA ?? "—", "sgpa", ClipboardList, "text-sky-700 dark:text-sky-300"],
    ["Avg. CGPA", data.avgCGPA ?? "—", "cgpa", GraduationCap, "text-violet-700 dark:text-violet-300"],
  ];
  return <div className="max-w-7xl mx-auto space-y-5 pb-4">
    <div className="grid grid-cols-2 xl:grid-cols-4 gap-3 sm:gap-5">
      {cards.map(([title, value, field, Icon, color]) =>
        <div key={title} className="neu-raised p-4 sm:p-5">
          <div className="flex gap-1 justify-between items-center text-sm font-semibold">
            {title}{createElement(Icon, {className: color + " shrink-0", size: 18})}
          </div>
          <p className={"text-3xl tracking-tight font-bold tabular-nums my-1.5 " + color}>{value}</p>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {field in coverage ? coverage[field] + " of " + totalStudents + " recorded" : field}
          </p>
        </div>)}
    </div>
    <div className="grid lg:grid-cols-2 gap-5">
      <section className="neu-raised p-5 sm:p-6">
        <h2 className="font-bold flex gap-2 items-center">Follow-up
          <span className="text-xs bg-amber-100 text-amber-900 rounded-lg px-2 py-1">{followUpCount}</span>
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-2 mb-3">
          Attendance below {thresholds.attendance}%, SGPA below {thresholds.sgpa}, or CGPA below {thresholds.cgpa}.
        </p>
        <div className="max-h-44 overflow-auto divide-y dark:divide-slate-700">
          {students.filter(s => s.follow_up.length).map(s =>
            <button key={s.student_id} className="w-full py-3 flex items-center gap-3 text-left text-sm hover:text-teal-600"
              onClick={() => setSelection({id: s.student_id})}>
              <span className="flex-1 min-w-0 break-words"><strong>{s.full_name}</strong>
                <span className="text-xs text-slate-500 ml-2">{s.roll_number}</span>
                <span className="block mt-1 text-xs font-medium text-amber-800 dark:text-amber-300">
                  {s.follow_up.map(key => metricNames[key] + " " + s[key] + (key === "attendance" ? "%" : "")).join(" · ")}
                </span>
              </span>
              <ArrowUpRight size={16}/>
            </button>)}
          {!followUpCount && <p className="text-sm">No recorded values below the thresholds.</p>}
        </div>
      </section>
      <Performance students={students}/>
    </div>
    <ProctorRoster students={students} thresholds={thresholds} onSelect={setSelection} refresh={refresh}/>
    {selection && <ReviewPanel selection={selection} onClose={() => setSelection(null)} refresh={refresh}/>}
  </div>;
}
