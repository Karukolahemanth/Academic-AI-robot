import React, { useEffect, useState, useMemo } from "react";
import axios from "axios";
import { departmentStats } from "../office";
import AcademicReport from "./AcademicReport";
import {
  Search, Filter, User, GraduationCap, Users, X, Award, Phone,
  Activity, LayoutList, Printer, ChartColumn,
  PieChart as PieIcon
} from "lucide-react";

// CHARTS LIBRARY
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  BarChart, Bar, PieChart, Pie, Cell, Legend
} from "recharts";

const HODStudents = () => {
  const [students, setStudents] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [selectedStudentId, setSelectedStudentId] = useState(null);

  // 🔹 Tab State
  const [activeTab, setActiveTab] = useState("analytics");

  // Filter States
  const [yearFilter, setYearFilter] = useState("");
  const [sectionFilter, setSectionFilter] = useState("");
  const [search, setSearch] = useState("");

  // 🧭 Fetch all students
  useEffect(() => {
    const fetchStudents = async () => {
      try {
        const token = localStorage.getItem("token");
        const res = await axios.get("/api/hod/students", {
          headers: { Authorization: `Bearer ${token}` },
        });
        setStudents(res.data);

      } catch (err) {
        setError(err.response?.data?.detail || "Department records could not be loaded.");
      } finally {
        setLoading(false);
      }
    };
    fetchStudents();
  }, []);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    return students.filter(student =>
      (!yearFilter || String(student.year) === yearFilter) &&
      (!sectionFilter || student.section === sectionFilter) &&
      [student.name, student.rollNumber].some(value => value.toLowerCase().includes(term))
    );
  }, [students, yearFilter, sectionFilter, search]);

  const stats = useMemo(() => departmentStats(students), [students]);
  const yearWiseData = stats.byYear;
  const cgpaDistributionData = stats.distribution;

  const handleRowClick = (student) => {
    setSelectedStudentId(student.id);
  };

  const closeModal = () => {
    setSelectedStudentId(null);
  };

  if (error) return <p role="alert" className="p-6">{error}</p>;
  if (loading) return <div className="p-10 text-center text-slate-400 font-bold italic animate-pulse">Syncing Records...</div>;

  return (
    <div className="max-w-7xl mx-auto space-y-6 relative">

      {/* 1. HEADER & TABS */}
      <div className="flex flex-col md:flex-row justify-between md:items-end gap-6 mb-4">
        <div>
          <h1 className="text-2xl font-black text-slate-800 dark:text-white">Department Overview</h1>
          <p className="text-xs font-bold text-slate-400 uppercase tracking-widest mt-1">Student records and academic reports</p>
        </div>

        <div className="flex p-1.5 rounded-xl neu-inset bg-slate-100 dark:bg-slate-900/50 w-full md:w-auto overflow-x-auto no-scrollbar">
          {[
            { id: "analytics", icon: <Activity size={14} />, label: "Analytics" },
            { id: "list", icon: <LayoutList size={14} />, label: "Student Directory" },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center justify-center flex-1 gap-2 px-2 sm:px-5 py-2.5 rounded-lg text-xs font-black uppercase sm:tracking-widest transition-all duration-300 whitespace-nowrap ${
                activeTab === tab.id
                  ? "neu-raised bg-white dark:bg-slate-800 text-indigo-600 shadow-sm transform scale-105"
                  : "text-slate-400 hover:text-slate-600"
              }`}
            >
              {tab.icon} {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* 2. TAB CONTENT AREA */}
      <div className="min-h-[500px]">

        {/* 📊 TAB 1: ANALYTICS OVERVIEW */}
        {activeTab === "analytics" && (
          <div className="space-y-6 animate-in fade-in slide-in-from-bottom-4">

            {/* Department KPIs */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <SummaryCard title="Total Students" value={stats.total} icon={<Users size={24} />} color="text-indigo-500" />
              <SummaryCard title="Dept Avg CGPA" value={stats.avgGPA} icon={<GraduationCap size={24} />} color="text-emerald-500" />
              <SummaryCard title="Avg Attendance" value={stats.avgAttendance} icon={<Activity size={24} />} color="text-amber-500" />
            </div>

            <p className="text-sm text-slate-600 dark:text-slate-300">
              Latest records · CGPA available for {stats.gradeCount} of {stats.total} students.
              {" "}Attendance available for {stats.attendanceCount} of {stats.total}. Missing values are excluded.
            </p>
            {!stats.gradeCount && <p className="p-5 text-sm">No semester CGPA records available.</p>}

            {/* Department Charts */}
            {stats.gradeCount > 0 && <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

              {/* Year-Wise Performance */}
              <div className="p-6 rounded-[2rem] neu-raised bg-white dark:bg-slate-900 border border-white/20">
                <h3 className="flex items-center gap-2 text-sm font-black uppercase tracking-widest text-slate-500 mb-6">
                  <ChartColumn size={16} /> Average CGPA By Year
                </h3>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 300, height: 200 }}>
                    <BarChart data={yearWiseData}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                      <XAxis dataKey="name" tick={{fontSize: 10, fill: '#94a3b8'}} axisLine={false} tickLine={false} />
                      <YAxis domain={[0, 10]} tick={{fontSize: 10, fill: '#94a3b8'}} axisLine={false} tickLine={false} />
                      <Tooltip cursor={{fill: 'transparent'}} contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }} />
                      <Bar dataKey="avgGPA" fill="#6366f1" radius={[8, 8, 0, 0]} barSize={40} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* CGPA Distribution */}
              <div className="p-6 rounded-[2rem] neu-raised bg-white dark:bg-slate-900 border border-white/20">
                <h3 className="flex items-center gap-2 text-sm font-black uppercase tracking-widest text-slate-500 mb-6">
                  <PieIcon size={16} /> Department CGPA Distribution
                </h3>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 300, height: 200 }}>
                    <PieChart>
                      <Pie
                        data={cgpaDistributionData}
                        cx="50%" cy="50%"
                        innerRadius={60} outerRadius={80}
                        paddingAngle={5}
                        dataKey="value"
                      >
                        {cgpaDistributionData.map((entry, index) => (
                          <Cell key={`cell-${index}`} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 4px 12px rgba(0,0,0,0.1)' }} />
                      <Legend verticalAlign="bottom" height={36} iconType="circle" />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </div>

            </div>}
          </div>
        )}

        {/* 🧾 TAB 2: STUDENT DIRECTORY */}
        {activeTab === "list" && (
          <div className="space-y-6 animate-in fade-in slide-in-from-bottom-4">

            {/* Controls: Search & Filters */}
            <div className="p-2 rounded-2xl neu-raised bg-slate-50/50 dark:bg-slate-900/20 border border-white/20 flex flex-col md:flex-row items-center gap-4">
              <div className="flex-1 w-full relative group">
                <div className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400 group-focus-within:text-indigo-500 transition-colors">
                    <Search size={18} />
                </div>
                <input
                  type="text"
                  aria-label="Search students" placeholder="Search by Name or Roll No..."
                  className="w-full pl-12 pr-4 py-3 rounded-xl neu-inset bg-transparent outline-none text-sm font-bold text-slate-700 dark:text-white placeholder-slate-400/70"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>

              <div className="flex flex-wrap gap-3 w-full md:w-auto">
                <div className="relative">
                  <Filter size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
                  <select
                    className="pl-9 pr-8 py-3 rounded-xl neu-inset bg-transparent outline-none text-xs font-black uppercase tracking-widest text-slate-600 dark:text-slate-300 cursor-pointer hover:text-indigo-500 transition-colors appearance-none"
                    aria-label="Year" value={yearFilter}
                    onChange={(e) => setYearFilter(e.target.value)}
                  >
                    <option value="">All Years</option>
                    {[...new Set(students.map(s => s.year).filter(Boolean))].sort().map(year =>
                      <option key={year} value={year}>Year {year}</option>)}
                  </select>
                </div>

                <div className="relative">
                  <Users size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
                  <select
                    className="pl-9 pr-8 py-3 rounded-xl neu-inset bg-transparent outline-none text-xs font-black uppercase tracking-widest text-slate-600 dark:text-slate-300 cursor-pointer hover:text-indigo-500 transition-colors appearance-none"
                    aria-label="Section" value={sectionFilter}
                    onChange={(e) => setSectionFilter(e.target.value)}
                  >
                    <option value="">All Sections</option>
                    {[...new Set(students.map(s => s.section).filter(Boolean))].sort().map(section =>
                      <option key={section} value={section}>Section {section}</option>)}
                  </select>
                </div>
              </div>
            </div>

            {/* Students Table */}
            <div className="rounded-[1.5rem] neu-raised bg-white dark:bg-slate-900 border border-white/20 overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-100 dark:border-slate-800 text-[10px] font-black uppercase tracking-widest text-slate-400">
                      <th className="p-5">Roll No</th>
                      <th className="p-5">Name</th>
                      <th className="p-5">Year</th>
                      <th className="p-5">Section</th>
                      <th className="p-5">Attendance</th>
                      <th className="p-5 text-center">CGPA</th>
                      <th className="p-5">Proctor</th>
                    </tr>
                  </thead>
                  <tbody className="text-sm font-medium text-slate-600 dark:text-slate-300 divide-y divide-slate-50 dark:divide-slate-800/50">
                    {filtered.length === 0 ? (
                      <tr>
                        <td colSpan="7" className="p-10 text-center text-slate-400 italic">No student records match your filters.</td>
                      </tr>
                    ) : (
                      filtered.map(stu => (
                        <tr
                          key={stu.id}
                          onClick={() => handleRowClick(stu)}
                          className="group cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors"
                        >
                          <td className="p-5 font-bold text-indigo-500 group-hover:text-indigo-600 transition-colors"><button type="button" aria-label={"View report for " + stu.name}>{stu.rollNumber}</button></td>
                          <td className="p-5 font-bold text-slate-800 dark:text-white">{stu.name}</td>
                          <td className="p-5">{stu.year}</td>
                          <td className="p-5">
                              <span className="px-2 py-1 rounded text-[10px] font-black bg-slate-100 dark:bg-slate-700 text-slate-500">{stu.section}</span>
                          </td>
                          <td className="p-5">{stu.attendance == null ? "—" : stu.attendance + "%"}</td>
                          <td className="p-5 text-center font-bold text-slate-700 dark:text-slate-200">
                              {stu.gpa?.toFixed(2) ?? "—"}
                          </td>
                          <td className="p-5 text-xs text-slate-500">{stu.proctor || "Unassigned"}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>

          </div>
        )}
      </div>

      {/* 🪟 Detailed Modal */}
      {selectedStudentId && (
        <StudentDetailModal
          studentId={selectedStudentId}
          onClose={closeModal}
        />
      )}
    </div>
  );
};

// --------------------------------------------------------------------------
// 🔹 Summary Card Component
// --------------------------------------------------------------------------
const SummaryCard = ({ title, value, icon, color }) => (
  <div className="p-6 rounded-[1.5rem] neu-raised bg-white dark:bg-slate-900 border border-white/20 flex items-center justify-between group hover:-translate-y-1 transition-transform">
    <div>
      <p className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-2">{title}</p>
      <p className={`text-4xl font-black ${color} tracking-tighter`}>{value}</p>
    </div>
    <div className={`p-4 rounded-2xl neu-inset bg-slate-50 dark:bg-slate-900/50 ${color}`}>
      {icon}
    </div>
  </div>
);

// --------------------------------------------------------------------------
// 🔹 Student Detail Modal (Graph + Cards + Personal Details)
// --------------------------------------------------------------------------
const StudentDetailModal = ({ studentId, onClose }) => {
  const [details, setDetails] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchDetails = async () => {
      try {
        const token = localStorage.getItem("token");
        const res = await axios.get(`/api/hod/students/${studentId}`, {
          headers: { Authorization: `Bearer ${token}` }
        });
        setDetails(res.data);
      } catch {
        setDetails(null);
      } finally {
        setLoading(false);
      }
    };
    fetchDetails();
  }, [studentId]);

  const semesterData = details?.student_semester_summaries.map(row => ({
    sem: "Sem " + row.semester, sgpa: row.sgpa, cgpa: row.cgpa,
  })) || [];

  return (
    <div role="dialog" aria-modal="true" aria-label="Student academic report" onKeyDown={event => { if (event.key === "Escape") onClose(); }} className="fixed inset-0 bg-black/40 backdrop-blur-sm flex items-center justify-center z-[100] animate-in fade-in duration-300 p-4" onClick={onClose}>
      <div className="bg-white dark:bg-slate-900 rounded-[2rem] shadow-2xl w-full max-w-4xl max-h-[90vh] overflow-y-auto relative neu-raised border border-white/20" onClick={(e) => e.stopPropagation()}>

        {/* Modal Header */}
        <div className="sticky top-0 z-10 bg-white/90 dark:bg-slate-900/90 backdrop-blur-md border-b border-slate-100 dark:border-slate-800 p-3 sm:p-6 gap-2 flex justify-between items-center">
           <div>
              <h3 className="text-base sm:text-xl break-words font-black text-slate-800 dark:text-white uppercase tracking-tight">{details?.full_name || "Student Details"}</h3>
              <p className="text-xs font-bold text-indigo-500 uppercase tracking-widest mt-1">Academic report</p>
           </div>
           {details && <button onClick={() => window.print()} className="ml-auto mr-2 shrink-0 whitespace-nowrap rounded-lg bg-indigo-600 text-white px-3 py-2 text-sm flex items-center gap-2">
             <Printer size={16}/> Print / PDF
           </button>}
           <button autoFocus aria-label="Close report" onClick={onClose} className="p-2 rounded-full hover:bg-rose-50 hover:text-rose-500 text-slate-400 transition-all">
             <X size={20} />
           </button>
        </div>

        {loading ? (
          <div className="py-20 text-center flex flex-col items-center gap-4 text-slate-400">
             <div className="w-8 h-8 border-4 border-indigo-500 border-t-transparent rounded-full animate-spin" />
             <span className="text-xs font-bold uppercase tracking-widest">Fetching Details...</span>
          </div>
        ) : details ? (
          <div className="p-4 sm:p-8 space-y-8">

            {/* 1. Identity & Metrics */}
            <div className="p-6 rounded-[1.5rem] neu-raised bg-slate-50 dark:bg-slate-800/50 flex flex-col md:flex-row gap-6">
               <div className="h-20 w-20 rounded-2xl bg-indigo-500 flex items-center justify-center text-white text-3xl font-black shadow-lg shadow-indigo-500/30">
                {details.full_name?.charAt(0)}
              </div>
              <div className="flex-1">
                 <h3 className="text-xl font-bold text-slate-800 dark:text-white">{details.full_name}</h3>
                 <p className="text-sm font-semibold text-indigo-500">{details.roll_number}</p>
                 <div className="flex gap-4 mt-4">
                    <div>
                        <p className="text-[10px] font-black uppercase text-slate-400">Current CGPA</p>
                        <p className="text-2xl font-black text-amber-500">{details.gpa?.toFixed(2) ?? "—"}</p>
                    </div>
                    <div>
                        <p className="text-[10px] font-black uppercase text-slate-400">Attendance</p>
                        <p className="text-2xl font-black text-emerald-500">{details.attendance_percentage == null ? "—" : details.attendance_percentage + "%"}</p>
                    </div>
                 </div>
              </div>
            </div>

            {/* 2. Personal Details */}
            <section>
               <div className="flex items-center gap-2 mb-4 text-indigo-500"><User size={18} /><h4 className="text-sm font-black uppercase tracking-widest">Personal Details</h4></div>
               <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <DetailBox label="Department" value={details.department} />
                  <DetailBox label="Year" value={details.year_group} />
                  <DetailBox label="Section" value={details.section} />
                  <DetailBox label="Gender" value={details.gender} />
                  <DetailBox label="DOB" value={details.dob} />
                  <DetailBox label="Phone" value={details.phone} />
                  <DetailBox label="College Email" value={details.email} full />
               </div>
            </section>

            <div className="h-px bg-slate-100 dark:bg-slate-800" />

            {/* 3. Guardian Info */}
            <section>
               <div className="flex items-center gap-2 mb-4 text-amber-500"><Users size={18} /><h4 className="text-sm font-black uppercase tracking-widest">Guardian Info</h4></div>
               <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-100 dark:border-slate-800">
                     <p className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-1">Father</p>
                     <p className="font-bold text-slate-700 dark:text-slate-200">{details.father_name}</p>
                     <p className="text-xs text-slate-500 mt-1 flex items-center gap-2"><Phone size={10} /> {details.father_phone}</p>
                  </div>
                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-100 dark:border-slate-800">
                     <p className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-1">Mother</p>
                     <p className="font-bold text-slate-700 dark:text-slate-200">{details.mother_name}</p>
                     <p className="text-xs text-slate-500 mt-1 flex items-center gap-2"><Phone size={10} /> {details.mother_phone}</p>
                  </div>
               </div>
            </section>

            <div className="h-px bg-slate-100 dark:bg-slate-800" />

            {/* 4. Academic Performance */}
            <section>
                <div className="flex items-center gap-2 mb-4 text-emerald-500">
                   <Activity size={18} />
                   <h4 className="text-sm font-black uppercase tracking-widest">Academic Trends</h4>
                </div>

                {semesterData.some(row => row.sgpa != null || row.cgpa != null) && (
                <div className="h-48 w-full p-4 mb-6 rounded-2xl border border-slate-100 dark:border-slate-800 bg-white dark:bg-slate-900">
                  <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 300, height: 200 }}>
                    <LineChart data={semesterData}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                      <XAxis dataKey="sem" tick={{fontSize: 10, fill: '#94a3b8'}} axisLine={false} tickLine={false} />
                      <YAxis domain={[0, 10]} tick={{fontSize: 10, fill: '#94a3b8'}} axisLine={false} tickLine={false} />
                      <Tooltip contentStyle={{borderRadius: '12px', border: 'none'}} />
                      <Legend/>
                      <Line type="monotone" name="CGPA" dataKey="cgpa" stroke="#059669" strokeWidth={2}/>
                      <Line type="monotone" name="SGPA" dataKey="sgpa" stroke="#6366f1" strokeWidth={3} dot={{r: 4, fill: '#6366f1', strokeWidth: 2, stroke: '#fff'}} />
                    </LineChart>
                  </ResponsiveContainer>
               </div>)}
               <AcademicReport details={details}/>
            </section>

            <div className="h-px bg-slate-100 dark:bg-slate-800" />

            {/* 5. Extracurriculars */}
            <section>
               <div className="flex items-center gap-2 mb-4 text-purple-500"><Award size={18} /><h4 className="text-sm font-black uppercase tracking-widest">Extracurriculars</h4></div>
               {details.extracurriculars?.length ? (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {details.extracurriculars.map((act, idx) => (
                      <div key={idx} className="p-3 rounded-xl border border-slate-200 dark:border-slate-700 flex items-start gap-3">
                         <Award size={16} className="text-purple-400 mt-1 shrink-0" />
                         <div>
                            <p className="font-bold text-slate-700 dark:text-slate-200 text-sm">{act.activity_name}</p>
                            <p className="text-xs text-slate-500">{act.achievement_level} • {act.date?.substring(0, 10)}</p>
                         </div>
                      </div>
                    ))}
                  </div>
               ) : <p className="text-slate-400 italic text-sm">No activities recorded.</p>}
            </section>

            {/* 6. Proctor Info */}
            <div className="bg-indigo-50 dark:bg-indigo-900/20 p-4 rounded-xl flex items-center justify-between border border-indigo-100 dark:border-indigo-800">
                <span className="text-xs font-black uppercase tracking-widest text-indigo-400">Assigned Proctor</span>
                <span className="font-bold text-indigo-700 dark:text-indigo-300 flex items-center gap-2"><User size={14} /> {details.proctor}</span>
            </div>

          </div>
        ) : <p role="alert" className="p-6 text-center text-slate-500">This student report could not be loaded. Close it and try again.</p>}
      </div>
    </div>
  );
};

// Helper
const DetailBox = ({ label, value, full, highlight, icon }) => (
  <div className={`p-4 rounded-xl border border-slate-100 dark:border-slate-800 bg-white dark:bg-slate-800/50 ${full ? 'md:col-span-3' : ''}`}>
     <div className="flex items-center gap-2 text-slate-400 mb-1">
        {icon} <span className="text-[10px] font-black uppercase tracking-widest">{label}</span>
     </div>
     <p className={`font-bold text-sm truncate ${highlight === 'emerald' ? 'text-emerald-500' : 'text-slate-700 dark:text-slate-200'}`}>
       {value || "—"}
     </p>
  </div>
);

export default HODStudents;
