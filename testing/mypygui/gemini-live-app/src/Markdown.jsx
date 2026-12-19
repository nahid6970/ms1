import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import remarkBreaks from 'remark-breaks';
import remarkGfm from 'remark-gfm';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';

function formatAssistantMath(text) {
  let value = String(text || '').replace(/\$\$\$([\s\S]*?)\$\$\$/g, '$$$1$$');
  // Convert display delimiters to inline math delimiters. This also works inside
  // Markdown table cells, where adding block-level lines would break the table.
  value = value.replace(/\$\$([\s\S]*?)\$\$/g, (_, formula) => `$${formula.trim()}$`);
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

const BR_TAG_ONLY = /^\s*<br\s*\/?>\s*$/i;
const BR_TAG_GLOBAL = /<br\s*\/?>/gi;

function replaceBrInChildren(node) {
  if (!node || !Array.isArray(node.children)) return;
  const next = [];
  for (const child of node.children) {
    if (child.type === 'code') {
      next.push(child);
      continue;
    }
    if ((child.type === 'html' || child.type === 'inlineCode') && BR_TAG_ONLY.test(child.value || '')) {
      next.push({ type: 'break' });
      continue;
    }
    if (child.type === 'text' && BR_TAG_GLOBAL.test(child.value || '')) {
      BR_TAG_GLOBAL.lastIndex = 0;
      const parts = child.value.split(BR_TAG_GLOBAL);
      parts.forEach((part, idx) => {
        if (part) next.push({ type: 'text', value: part });
        if (idx < parts.length - 1) next.push({ type: 'break' });
      });
      continue;
    }
    replaceBrInChildren(child);
    next.push(child);
  }
  node.children = next;
}

function remarkBrTags() {
  return tree => {
    replaceBrInChildren(tree);
  };
}

export default function Markdown({ text }) {
  return <div className="markdown-content"><ReactMarkdown remarkPlugins={[remarkGfm, remarkMath, remarkBreaks, remarkBrTags]} rehypePlugins={[rehypeKatex]}>{formatAssistantMath(text)}</ReactMarkdown></div>;
}
