import katex from 'katex';
import 'katex/dist/katex.min.css';

export default function RenderedMath({
  value,
  inline = false,
}: {
  value: string;
  inline?: boolean;
}) {
  try {
    return (
      <span
        className={inline ? "math-inline" : "math-block"}
        dangerouslySetInnerHTML={{
          __html: katex.renderToString(value, {
            throwOnError: false,
            displayMode: !inline,
            trust: false,
            strict: false,
            maxExpand: 100,
            maxSize: 12,
          }),
        }}
      />
    );
  } catch {
    return <span>{value}</span>;
  }
}
