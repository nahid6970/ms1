import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import remarkBreaks from 'remark-breaks';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';

function formatAssistantMath(text) {
  let value = String(text || '').replace(/\$\$\$([\s\S]*?)\$\$\$/g, '$$$1$$');
  // remark-math recognizes display math as a block. Models often put $$...$$
  // inline after a list label or sentence, so isolate each display expression.
  value = value.replace(/\$\$([\s\S]*?)\$\$/g, (_, formula) => `\n\n$$\n${formula.trim()}\n$$\n\n`);
  const mathOrCode = /(\$\$[\s\S]*?\$\$|\$[^$\n]*\$|\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]|`[^`]*`)/g;
  const commands = /\\(?:sum|prod|int|lim|frac|dfrac|tfrac|sqrt|times|div|cdot)\b/g;
  const fractions = /\\(?:dfrac|tfrac|frac)\s*\{[^{}\n]*\}\s*\{[^{}\n]*\}/g;
  return value.split(mathOrCode).map((part, i) => {
    if (i % 2) return part;
    return part.split('\n').map(line => {
      const match = commands.exec(line); commands.lastIndex = 0;
      if (match && !line.includes('$')) {
        const colon = line.lastIndexOf(':', match.index);
        if (colon >= 0) return `${line.slice(0, colon + 1)} $${line.slice(colon + 1).trim()}$`;
      }
      return line.replace(fractions, formula => `$${formula}$`);
    }).join('\n');
  }).join('');
}

export default function Markdown({ text }) {
  return <div className="markdown-content"><ReactMarkdown remarkPlugins={[remarkMath, remarkBreaks]} rehypePlugins={[rehypeKatex]}>{formatAssistantMath(text)}</ReactMarkdown></div>;
}
