import { useEffect, useId, useState } from 'react';
import mermaid from 'mermaid';

mermaid.initialize({
  startOnLoad: false,
  theme: 'base',
  securityLevel: 'loose',
  themeVariables: {
    primaryColor: '#EFF6FF',
    primaryTextColor: '#0F274A',
    primaryBorderColor: '#1D4ED8',
    lineColor: '#334155',
    secondaryColor: '#F0FDFA',
    tertiaryColor: '#F8FAFC',
    fontFamily: 'Inter, sans-serif',
    fontSize: '13px',
  },
});

export default function MermaidDiagram({ title, description, chart }) {
  const uid = useId().replace(/:/g, '_');
  const [svg, setSvg] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    let mounted = true;
    const renderDiagram = async () => {
      try {
        const { svg: rendered } = await mermaid.render(`mermaid_${uid}`, chart.trim());
        if (mounted) {
          setSvg(rendered);
          setError('');
        }
      } catch (err) {
        if (mounted) {
          setError(err?.message || 'Diagram render error');
        }
      }
    };
    renderDiagram();
    return () => {
      mounted = false;
    };
  }, [chart, uid]);

  return (
    <div className="card-surface p-6">
      <div className="mb-4">
        <h3 className="text-base font-bold text-[#0F274A]">{title}</h3>
        {description && <p className="text-xs text-slate-500 mt-1">{description}</p>}
      </div>
      {error ? (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">
          {error}
        </div>
      ) : (
        <div
          className="w-full overflow-x-auto bg-slate-50/70 border border-slate-200 rounded-xl p-4 flex justify-center"
          dangerouslySetInnerHTML={{ __html: svg }}
        />
      )}
    </div>
  );
}
