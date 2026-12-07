export default function StatCard({ title, value, subtitle, icon: Icon, accent = 'navy', badge }) {
  const accentStyles = {
    navy: 'bg-[#0F274A]/10 text-[#0F274A]',
    blue: 'bg-blue-50 text-blue-700',
    teal: 'bg-teal-50 text-teal-700',
    green: 'bg-emerald-50 text-emerald-700',
    amber: 'bg-amber-50 text-amber-700',
    red: 'bg-red-50 text-red-700',
  };

  return (
    <div className="card-surface p-5 flex flex-col justify-between min-h-[126px]">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 truncate">{title}</p>
          <p className="mt-2 text-2xl font-bold text-slate-900 leading-tight">{value}</p>
        </div>
        {Icon && (
          <div className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${accentStyles[accent] || accentStyles.navy}`}>
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
      <div className="mt-3 flex items-center justify-between gap-2">
        {subtitle ? <span className="text-xs text-slate-500 truncate">{subtitle}</span> : <span />}
        {badge}
      </div>
    </div>
  );
}
