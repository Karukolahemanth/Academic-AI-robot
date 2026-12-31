import { useState } from "react";
import { ListChecks, NotebookPen } from "lucide-react";
import { useProctorData } from "../useProctorData";
import { ProctorRoster, RecordStatus, ReviewPanel } from "./ProctorRoster";

function Tasks({ tasks, api, refresh }) {
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function save(task) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      if (task) await api.patch("/tasks/" + task.task_id, {is_completed: !task.is_completed});
      else {
        await api.post("/tasks", { title: title.trim() });
        setTitle("");
      }
      await refresh();
    } catch {
      setError("The task could not be saved. Please try again.");
    } finally {
      setBusy(false);
    }
  }
  return <section className="neu-raised p-5 space-y-4">
    <div className="flex items-center gap-2">
      <ListChecks size={19} className="text-teal-600"/><h2 className="font-bold">My tasks</h2>
      <span className="ml-auto text-xs">{tasks.filter(t => !t.is_completed).length} open</span>
    </div>
    <form className="flex gap-2" onSubmit={e => { e.preventDefault(); if (title.trim()) save(); }}>
      <input required maxLength={255} disabled={busy} aria-label="Task title" placeholder="Add a follow-up task"
        className="min-w-0 flex-1 p-2.5 rounded-lg text-sm border dark:border-slate-600 bg-transparent"
        value={title} onChange={e => setTitle(e.target.value)}/>
      <button disabled={busy || !title.trim()} className="text-sm font-semibold px-4 bg-teal-700 text-white rounded-lg disabled:opacity-50">Add</button>
    </form>
    {error && <p role="alert" className="text-sm text-rose-600">{error}</p>}
    <div className="max-h-48 overflow-y-auto grid sm:grid-cols-2 gap-2">
      {tasks.map(t => <label key={t.task_id} className="flex gap-3 items-center text-sm p-3 rounded-lg bg-slate-50 dark:bg-slate-800">
        <input className="accent-teal-700 w-4 h-4 shrink-0" type="checkbox" checked={t.is_completed}
          disabled={busy} onChange={() => save(t)}/>
        <span className={"break-words min-w-0 " + (t.is_completed ? "line-through opacity-65" : "")}>{t.title}</span>
        <time className="ml-auto text-xs shrink-0" dateTime={t.createdAt}>{t.createdAt?.slice(0, 10)}</time>
      </label>)}
    </div>
  </section>;
}

export default function ProctorStudents({ reports = false }) {
  const { data, error, refresh, api } = useProctorData(reports ? "/dashboard" : "/students?summary_only=true");
  const [selection, setSelection] = useState(null);
  if (!data) return <RecordStatus error={error} retry={refresh}/>;
  return <div className="max-w-7xl mx-auto space-y-5">
    {!reports && <Tasks tasks={data.tasks} api={api} refresh={refresh}/>}
    {reports && <aside className="flex items-start gap-3 bg-teal-50 text-teal-900 dark:bg-teal-950 dark:text-teal-100 rounded-xl p-4 text-sm">
      <NotebookPen size={18} className="shrink-0"/>Printed reports exclude contacts and private observations.
    </aside>}
    <ProctorRoster students={data.students} thresholds={data.thresholds} onSelect={setSelection}
      refresh={refresh} reports={reports}/>
    {selection && <ReviewPanel selection={selection} onClose={() => setSelection(null)} refresh={refresh}/>}
  </div>;
}
