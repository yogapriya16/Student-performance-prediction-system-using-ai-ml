export default function StatusBadge({ label, variant }) {
  const autoVariant = () => {
    if (variant) return variant;
    const text = String(label || '').toLowerCase();
    if (text.includes('high') || text.includes('at-risk') || text.includes('fail') || text.includes('reject') || text.includes('critical')) {
      return 'danger';
    }
    if (text.includes('medium') || text.includes('needs improvement') || text.includes('pending') || text.includes('review') || text.includes('suspicious')) {
      return 'warning';
    }
    if (text.includes('low risk') || text.includes('excellent') || text.includes('good') || text.includes('pass') || text.includes('approved') || text.includes('resolved')) {
      return 'success';
    }
    return 'info';
  };

  const styles = {
    success: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    warning: 'bg-amber-50 text-amber-700 border-amber-200',
    danger: 'bg-red-50 text-red-700 border-red-200',
    info: 'bg-blue-50 text-blue-700 border-blue-200',
    neutral: 'bg-slate-100 text-slate-700 border-slate-200',
  };

  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border whitespace-nowrap ${styles[autoVariant()] || styles.neutral}`}>
      {label}
    </span>
  );
}
