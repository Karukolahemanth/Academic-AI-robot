import { useEffect, useRef, useState } from "react";
import { CalendarClock, Clock, Users, X } from "lucide-react";
import { displayTime, isNew, meetingOrder, officeInput, officeInstant, queueOrder } from "../office";
import { useVisits } from "../visits";

const labels = {
  Approved: "Approve now", Scheduled: "Schedule", Completed: "Complete",
  Rejected: "Reject", Cancelled: "Cancel visit",
};
const colors = {
  Approved: "text-teal-800 bg-teal-100", Pending: "text-amber-900 bg-amber-100",
  Scheduled: "text-indigo-800 bg-indigo-100", Completed: "text-emerald-800 bg-emerald-100",
  Rejected: "text-rose-800 bg-rose-100", Cancelled: "text-slate-700 bg-slate-200",
};
const choices = {
  Pending: ["Approved", "Scheduled", "Rejected", "Completed", "Cancelled"],
  Scheduled: ["Approved", "Scheduled", "Completed", "Cancelled"],
  Approved: ["Completed", "Cancelled"],
};

export function VisitCard({ visit, position, highlight = false }) {
  const { setDecision } = useVisits();
  const { state, visit_id: id } = visit;
  return (
    <article id={"visit-" + id} className={"rounded-2xl border p-4 bg-white dark:bg-slate-900 " +
      (highlight ? "border-indigo-500 ring-2 ring-indigo-200" : "border-slate-200 dark:border-slate-700")}>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-xs text-slate-500 dark:text-slate-400">
            #{id} · {visit.visitor_role}{position ? " · Queue " + position : ""}
            {isNew(visit) && <span className="ml-2 font-semibold text-indigo-600 dark:text-cyan-300">New</span>}
          </p>
          <h4 className="font-bold break-words mt-1">{visit.visitor_name}</h4>
        </div>
        <span className={"shrink-0 rounded-md px-2 py-1 text-xs font-semibold " + colors[state]}>{state}</span>
      </div>
      {visit.student_name && <p className="text-sm mt-1">Student · {visit.student_name} · {visit.related_student_roll}</p>}
      <p className="my-2 text-sm break-words text-slate-600 dark:text-slate-300">{visit.purpose}</p>
      <div className="space-y-1 text-xs text-slate-500 dark:text-slate-400">
        <p>Arrived · {displayTime(visit.check_in_time)}</p>
        {visit.scheduled_time && <p className="flex gap-1.5 items-center font-semibold text-indigo-600 dark:text-indigo-300">
          <CalendarClock size={14}/>{displayTime(visit.scheduled_time)} · 30 min
        </p>}
        {state === "Scheduled" && new Date(visit.scheduled_time) < Date.now() &&
          <p className="text-amber-700 dark:text-amber-300">Scheduled start has passed</p>}
        {visit.end_time && <p>Closed · {displayTime(visit.end_time)}</p>}
      </div>
      {visit.hod_notes && <p className="mt-3 text-sm rounded-lg bg-slate-50 dark:bg-slate-800 p-3 break-words whitespace-pre-wrap">
        <strong>Private notes</strong> · {visit.hod_notes}
      </p>}
      {choices[state] && <div className="mt-4 flex flex-wrap items-center gap-2">
        {choices[state].map((action, i) => (
          <button key={action} onClick={() => setDecision({ visit, action })}
            className={"rounded-lg px-3 py-2 text-xs font-semibold " +
              (i === 0 ? "bg-indigo-600 hover:bg-indigo-700 text-white"
                : ["Rejected", "Cancelled"].includes(action) ? "text-rose-600 dark:text-rose-300 hover:bg-rose-500/10"
                : "bg-slate-100 hover:bg-indigo-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200")}>
            {action === "Scheduled" && state === "Scheduled" ? "Reschedule" : labels[action]}
          </button>
        ))}
      </div>}
    </article>
  );
}

export function DecisionDialog() {
  const { decision: { visit, action }, saveDecision, setDecision, refresh } = useVisits();
  const dialog = useRef(null);
  const [when, setWhen] = useState(officeInput(visit.scheduled_time));
  const [notes, setNotes] = useState(visit.hod_notes || "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const scheduling = action === "Scheduled";
  const label = scheduling && visit.state === "Scheduled" ? "Reschedule" : labels[action];
  useEffect(() => {
    const el = dialog.current;
    el.showModal();
    return () => el.close();
  }, []);

  async function submit(event) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    try {
      await saveDecision({ scheduled_time: scheduling ? officeInstant(when) : null, hod_notes: notes.trim() || null });
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save the decision. Check your connection.");
      setSaving(false);
      refresh();
    }
  }
  return (
    <dialog ref={dialog} aria-labelledby="decision-title" onCancel={e => {
      if (saving) e.preventDefault(); else setDecision(null);
    }} className="w-[min(92vw,28rem)] rounded-2xl shadow-2xl backdrop:bg-slate-950/50 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100">
      <form className="p-6 space-y-5" onSubmit={submit}>
        <div className="flex justify-between items-start gap-4">
          <div>
            <h3 id="decision-title" className="font-bold text-xl">{label}</h3>
            <p className="text-sm mt-1 break-words">#{visit.visit_id} · {visit.visitor_name}</p>
          </div>
          <button type="button" aria-label="Close" disabled={saving} onClick={() => setDecision(null)}><X size={20}/></button>
        </div>
        {scheduling && <div>
          <label className="font-semibold text-sm">Start time · IST, 30 minutes
            <input type="datetime-local" required value={when} min={officeInput(Date.now())}
              onChange={e => setWhen(e.target.value)} className="block mt-2 border rounded-lg p-3 w-full bg-transparent" />
          </label>
          <button type="button" className="mt-2 text-sm text-indigo-600 dark:text-cyan-300"
            onClick={() => setWhen(officeInput((Math.ceil(Date.now() / 60000) + 30) * 60000))}>Set for 30 minutes from now</button>
        </div>}
        {action === "Approved" && <p className="text-sm">Reserve the next 30 minutes and ask the visitor to meet you now.</p>}
        {["Rejected", "Completed", "Cancelled"].includes(action) &&
          <p className="text-sm">This closes the request. The decision cannot be changed afterward.</p>}
        <label className="block text-sm font-semibold">Private HOD notes (optional)
          <textarea className="mt-2 block w-full rounded-lg border p-3 bg-transparent font-normal"
            rows={3} maxLength={2000} value={notes} onChange={e => setNotes(e.target.value)}/>
        </label>
        <p className="text-xs text-slate-500 dark:text-slate-300">Only the decision and meeting time appear on the visitor’s active ticket.</p>
        {error && <p role="alert" className="text-sm text-rose-600 dark:text-rose-300">{error}</p>}
        <div className="flex justify-end gap-3">
          <button type="button" disabled={saving} onClick={() => setDecision(null)}>Back</button>
          <button disabled={saving} className="px-4 py-2 bg-indigo-600 text-white rounded-lg font-semibold">{saving ? "Saving…" : label}</button>
        </div>
      </form>
    </dialog>
  );
}

export default function HODAppointments({ view }) {
  const { visits, loading, error } = useVisits();
  const queue = view === "left_stack";
  const rows = queue ? visits.filter(v => v.state === "Pending").sort(queueOrder)
    : visits.filter(v => ["Approved", "Scheduled"].includes(v.state)).sort(meetingOrder);
  return (
    <div className="neu-raised p-5 space-y-3">
      <h3 className="flex items-center gap-2 font-bold">
        {queue ? <Users size={19}/> : <Clock size={19}/>}
        {queue ? "Waiting for review" : "Approved & scheduled"}
        <span className="ml-auto tabular-nums text-sm text-slate-500">{rows.length}</span>
      </h3>
      {loading ? <p>Loading visits…</p> : !rows.length && <p className="text-sm text-slate-500">
        {error ? "Visit data unavailable." : queue ? "No visitors are waiting." : "No meetings scheduled."}
      </p>}
      {rows.map((visit, i) => <VisitCard key={visit.visit_id} visit={visit} position={queue ? i + 1 : null}/>)}
    </div>
  );
}
