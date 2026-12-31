import HODToDoList from './HODToDoList.jsx';
import HODAppointments from './HODAppointments.jsx';
import HODAvailabilityEditor from './HODAvailabilityEditor.jsx';

// --- HOD Home View ---
export default function HODHome() {
    return (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 lg:gap-8 items-start">

            <div className="flex flex-col gap-6 lg:gap-8">
                <section className="animate-in fade-in slide-in-from-bottom-2 duration-500">
                    <HODAvailabilityEditor />
                </section>

                <section className="animate-in fade-in slide-in-from-bottom-4 duration-1000">
                    <HODAppointments view="left_stack" />
                </section>
            </div>

            <div className="flex flex-col gap-6 lg:gap-8">
                <section className="animate-in fade-in slide-in-from-bottom-3 duration-700">
                    <HODToDoList />
                </section>

                <section className="animate-in fade-in slide-in-from-bottom-4 duration-1000">
                    <HODAppointments view="right_stack" />
                </section>
            </div>
        </div>
    );
}
