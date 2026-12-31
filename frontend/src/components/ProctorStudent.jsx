import { useEffect, useRef, useState } from "react";
import { ArrowLeft, Check, LockKeyhole, Pencil, Printer, X } from "lucide-react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { displayTime } from "../office";
import { contactChanges, contactDraft, contactFields, metricText, reportFor, semesters } from "../proctor";
import { useProctorData } from "../useProctorData";
import AcademicReport from "./AcademicReport";

const primary = "inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-teal-700 hover:bg-teal-800 text-white font-semibold text-sm disabled:opacity-50";
const field = "w-full mt-1 text-sm border dark:border-slate-600 rounded-lg p-2.5 bg-white dark:bg-slate-800";

function Contacts({ details, save, busy }) {
  const [draft, setDraft] = useState(null);
  const [original, setOriginal] = useState(null);
  const [notice, setNotice] = useState("");
  if (details.contact_conflict) return <p role="alert">Multiple contact records exist. Ask the department to reconcile them before editing.</p>;
  const values = draft || contactDraft(details);
  const changed = draft && contactChanges(original, draft);

  async function submit(e) {
    e.preventDefault();
    if (await save({ personal_info: changed })) {
      setDraft(null);
      setNotice("Contacts saved.");
    }
  }

  return <form className="space-y-5" onSubmit={submit}>
    <div className="flex justify-between gap-3 items-center flex-wrap">
      <h3 className="font-bold">Personal details</h3>
      {draft ? <div className="flex gap-4">
        <button type="button" disabled={busy} onClick={() => setDraft(null)}>Cancel</button>
        <button className={primary} disabled={busy || !Object.keys(changed).length}><Check size={16}/>Save changes</button>
      </div> : <button type="button" className={primary} onClick={() => {
        setNotice(""); setOriginal(values); setDraft(values);
      }}><Pencil size={15}/>Edit contacts</button>}
    </div>
    {notice && <p className="text-sm text-teal-700 dark:text-teal-300" role="status">{notice}</p>}
    {draft && <p className="text-sm text-amber-800 dark:text-amber-200 bg-amber-100/50 dark:bg-amber-900/30 p-3 rounded-lg">
      Student and parent mobile numbers receive verification codes. Confirm changes with the student or family before saving.
    </p>}
    <dl className="grid grid-cols-2 sm:grid-cols-3 gap-4 text-sm">
      {[["Date of birth", details.dob], ["Gender", details.gender], ["Admission", details.admission_type],
        ["Joining year", details.joining_year], ["Completion year", details.completion_year], ["Proctor", details.proctor]]
        .map(([name, value]) => <div key={name}><dt className="text-slate-500 dark:text-slate-400 text-xs">{name}</dt>
          <dd className="break-words mt-1">{value || "—"}</dd></div>)}
    </dl>
    <div className="grid sm:grid-cols-2 gap-4">
      {contactFields.map(([name, label, type]) => {
        const props = { name, disabled: busy, value: values[name], className: field,
          onChange: e => setDraft(prev => ({...prev, [name]: e.target.value})) };
        return <label key={name} className={"text-xs text-slate-500 dark:text-slate-400 " + (type === "textarea" ? "sm:col-span-2" : "")}>
          {label}
          <span className="block text-sm text-slate-800 dark:text-slate-100 mt-1 break-words">
            {!draft ? values[name] || "—" : type === "textarea" ?
              <textarea rows={3} maxLength={2000} {...props}/> :
              <input type={type || "text"} maxLength={type === "tel" ? 50 : 100} {...props}/>}
          </span>
        </label>;
      })}
    </div>
  </form>;
}

function Observations({ details, save, busy }) {
  const [note, setNote] = useState("");
  if (!details.observations_enabled) return <p className="text-sm">Private observations are unavailable until the optional Phase 4 migration is applied.</p>;
  return <section className="space-y-4">
    <p className="flex items-start gap-2 text-sm text-slate-600 dark:text-slate-300">
      <LockKeyhole size={17} className="shrink-0"/>Visible only to you while this student is assigned to you. Excluded from reports.
    </p>
    <form onSubmit={async e => {
      e.preventDefault();
      if (note.trim() && await save({ observation: note.trim() })) setNote("");
    }}>
      <label className="font-semibold text-sm">New observation
        <textarea required maxLength={2000} disabled={busy} rows={4} className={field + " font-normal"}
          value={note} onChange={e => setNote(e.target.value)} placeholder="Record a discussion or next step"/>
      </label>
      <button disabled={busy || !note.trim()} className={primary + " mt-3"}>Save observation</button>
    </form>
    {!details.observations.length && <p className="text-sm">No observations yet.</p>}
    {details.observations.map(n => <article key={n.id} className="p-4 rounded-lg bg-slate-50 dark:bg-slate-800">
      <time className="text-xs text-slate-500 dark:text-slate-400" dateTime={n.created_at}>{displayTime(n.created_at)}</time>
      <p className="mt-2 whitespace-pre-wrap break-words text-sm">{n.observation}</p>
    </article>)}
  </section>;
}

function AcademicView({ details, refresh }) {
  const [semester, setSemester] = useState("");
  const [printing, setPrinting] = useState(false);
  const selected = semesters(details);
  const report = reportFor(details, semester);
  const trend = report.student_semester_summaries.map(row => ({...row, term: "Sem " + row.semester}));

  async function print() {
    setPrinting(true);
    const current = await refresh();
    setPrinting(false);
    if (current) window.requestAnimationFrame(() => window.print());
  }
  return <div className="space-y-5">
    <div className="flex items-center justify-between gap-2 flex-wrap">
      <select aria-label="Report semester" value={semester} onChange={e => setSemester(e.target.value)}
        className="px-3 py-2 text-sm rounded-lg border dark:border-slate-600 bg-white dark:bg-slate-800">
        <option value="">All semesters</option>
        {selected.map(n => <option key={n} value={n}>Semester {n}</option>)}
      </select>
      <button onClick={print} className={primary} disabled={printing}><Printer size={16}/>Print / PDF</button>
    </div>
    <div className="grid grid-cols-3 gap-2 sm:gap-4">
      {[["Attendance", metricText("attendance", report.attendance_percentage)],
        ["SGPA", metricText("sgpa", report.sgpa)], ["CGPA", metricText("cgpa", report.gpa)]].map(([label, value]) =>
        <div key={label} className="p-3 sm:p-4 rounded-xl bg-teal-50 dark:bg-teal-950 text-teal-900 dark:text-teal-100">
          <p className="text-xs">{label}</p><strong className="text-xl">{value}</strong>
        </div>)}
    </div>
    <p className="text-xs text-slate-500 dark:text-slate-400">
      {semester ? "Semester " + semester : "Latest recorded values"} · A dash means unavailable. Activities cover all semesters.
    </p>
    {trend.length > 1 && trend.some(row => row.sgpa != null || row.cgpa != null) && <section>
      <h3 className="font-semibold text-sm mb-3">Semester performance</h3>
      <ResponsiveContainer width="100%" height={205} initialDimension={{width:300,height:205}}>
        <LineChart data={trend} margin={{top:8,right:20,left:-25,bottom:0}}>
          <CartesianGrid strokeDasharray="3 4" vertical={false}/>
          <XAxis dataKey="term" tick={{fontSize:11}}/><YAxis domain={[0,10]} tick={{fontSize:11}}/>
          <Tooltip contentStyle={{background:"#fff", color:"#334155",borderRadius:10}}/><Legend/>
          <Line dataKey="sgpa" name="SGPA" stroke="#0d9488" strokeWidth={2.5} isAnimationActive={false}/>
          <Line dataKey="cgpa" name="CGPA" stroke="#6366f1" strokeWidth={2.5} isAnimationActive={false}/>
        </LineChart>
      </ResponsiveContainer>
    </section>}
    <AcademicReport details={report} audience="Proctor" semester={semester} showActivities/>
  </div>;
}

export default function ProctorStudent({ studentId, initialTab, onClose }) {
  const path = "/students/" + studentId;
  const { data, error, refresh, api } = useProctorData(path);
  const [tab, setTab] = useState(initialTab);
  const [busy, setBusy] = useState(false);
  const [saveError, setSaveError] = useState("");
  const dialog = useRef(null);

  useEffect(() => {
    const el = dialog.current;
    el.showModal();
    return () => el.close();
  }, []);

  async function save(payload) {
    if (busy) return false;
    setSaveError("");
    setBusy(true);
    try {
      await api.put(path, payload);
      await refresh();
      return true;
    } catch (err) {
      if ([403, 404].includes(err.response?.status)) await refresh();
      else setSaveError(err.response?.data?.detail || "Could not confirm the change. Reload the record before retrying.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  return <dialog ref={dialog} aria-labelledby="record-title" className="w-[94vw] max-w-4xl rounded-2xl max-h-[92vh] backdrop:bg-slate-950/50 shadow-xl bg-white text-slate-800 dark:bg-slate-900 dark:text-white"
    onCancel={e => { e.preventDefault(); if (!busy) onClose(); }}>
    <header className="sticky top-0 z-10 bg-white dark:bg-slate-900 border-b dark:border-slate-700">
      <div className="flex justify-between items-center gap-3 p-4 sm:p-6">
        <div className="min-w-0">
          <h2 id="record-title" className="font-bold text-xl break-words">{data?.full_name || "Student profile"}</h2>
          {data && <p className="mt-1 text-sm text-slate-500 dark:text-slate-400 break-words">{data.roll_number} · {data.department || "—"} · Year {data.year_group || "—"} · Section {data.section || "—"}</p>}
        </div>
        <button aria-label="Close profile" className="p-2 hover:bg-slate-500/10 rounded-lg" disabled={busy} onClick={onClose}><X size={20}/></button>
      </div>
      {data && <div className="flex justify-between sm:justify-start sm:gap-6 px-3 sm:px-6 text-xs sm:text-sm">
        {["Academic record", "Contacts", "Observations"].map(label =>
          <button key={label} disabled={busy} aria-pressed={tab === label}
            onClick={() => {setTab(label);setSaveError("");dialog.current.scrollTop = 0;}}
            className={"p-2 font-semibold border-b-2 " + (tab === label ? "border-teal-600 text-teal-700 dark:text-teal-300" : "border-transparent")}>{label}</button>)}
      </div>}
    </header>
    <div className="p-4 sm:p-6 space-y-4">
      {saveError && <p role="alert" className="text-sm text-rose-600 dark:text-rose-300">{saveError}</p>}
      {!data ? <div role={error ? "alert" : "status"} className="text-sm">
        {error || "Loading profile…"} {error && <button className="underline" onClick={refresh}>Retry</button>}
      </div> : tab === "Academic record" ? <AcademicView details={data} refresh={refresh}/> :
        tab === "Contacts" ? <Contacts details={data} save={save} busy={busy}/> :
        <Observations details={data} save={save} busy={busy}/>}
      <button disabled={busy} onClick={onClose} className="text-sm flex items-center gap-2 p-2"><ArrowLeft size={16}/>Back to students</button>
    </div>
  </dialog>;
}
