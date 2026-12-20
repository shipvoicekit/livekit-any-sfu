import { CodeBlock, CodeBlockCopyButton, type CodeBlockLine } from '@/components/reui/code-block/code-block';

/** A ReUI code block whose lines were highlighted at build time, so shiki never reaches the browser. */
export default function Code({ code, language, lines }: { code: string; language?: string; lines: CodeBlockLine[] }) {
  return (
    <CodeBlock code={code} language={language} lines={lines} className="not-prose">
      <CodeBlockCopyButton labels={{ copy: 'Copy code', copied: 'Copied' }} />
    </CodeBlock>
  );
}
