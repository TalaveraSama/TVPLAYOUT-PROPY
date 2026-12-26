import styled from 'styled-components';

export const PageBody = styled.div`
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px;
  max-width: 1200px;
  width: 100%;
  margin: 0 auto;
  box-sizing: border-box;
`;

export const Card = styled.div`
  background-color: var(--color-surface-02);
  border: 1px solid var(--color-surface-04);
  border-radius: var(--border-radius);
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
`;

export const CardHeader = styled.div`
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;

  h2 {
    margin: 0;
    font-size: 14px;
    font-weight: 600;
  }
`;

export const StatusBadge = styled.span<{ $tone: 'ok' | 'warn' | 'err' | 'muted' }>`
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  background-color: ${({ $tone }) =>
    $tone === 'ok'
      ? 'rgba(26, 160, 70, 0.2)'
      : $tone === 'warn'
        ? 'rgba(220, 160, 0, 0.2)'
        : $tone === 'err'
          ? 'rgba(220, 60, 60, 0.2)'
          : 'rgba(140, 140, 140, 0.2)'};
  color: ${({ $tone }) =>
    $tone === 'ok'
      ? 'var(--color-green, #3fb950)'
      : $tone === 'warn'
        ? 'var(--color-yellow, #d29922)'
        : $tone === 'err'
          ? 'var(--color-red, #f85149)'
          : 'var(--color-text-dim)'};
`;

export const MetaGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 8px 16px;
  font-size: 12px;
`;

export const MetaItem = styled.div`
  display: flex;
  flex-direction: column;
  gap: 2px;

  .label {
    color: var(--color-text-dim);
  }

  .value {
    font-family: var(--font-family-mono), monospace;
    word-break: break-all;
  }
`;

export const TwoColGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(380px, 1fr));
  gap: 12px;
`;

export const Notice = styled.div<{ $tone?: 'info' | 'warn' | 'err' }>`
  padding: 8px 12px;
  border-radius: var(--border-radius);
  font-size: 12px;
  line-height: 1.4;
  border-left: 3px solid
    ${({ $tone }) =>
      $tone === 'err'
        ? 'var(--color-red, #f85149)'
        : $tone === 'warn'
          ? 'var(--color-yellow, #d29922)'
          : 'var(--color-violet, #7c6bf0)'};
  background-color: var(--color-surface-01);
`;

export const SliderRow = styled.div`
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;

  input[type='range'] {
    flex: 1;
  }

  .readout {
    min-width: 56px;
    text-align: right;
    font-family: var(--font-family-mono), monospace;
    font-size: 12px;
  }
`;

export const FillGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(4, minmax(64px, 1fr));
  gap: 8px;
  width: 100%;

  label {
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-size: 11px;
    color: var(--color-text-dim);
  }
`;

export const InlineRow = styled.div`
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
`;

export const XmlPreview = styled.pre`
  margin: 0;
  padding: 10px 12px;
  background-color: var(--color-surface-01);
  border: 1px solid var(--color-surface-04);
  border-radius: var(--border-radius);
  font-family: var(--font-family-mono), monospace;
  font-size: 11px;
  line-height: 1.45;
  overflow-x: auto;
  max-height: 360px;
  white-space: pre;
`;

export const PathTable = styled.div`
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 4px 12px;
  font-size: 12px;

  .key {
    color: var(--color-text-dim);
  }

  .val {
    font-family: var(--font-family-mono), monospace;
    word-break: break-all;
  }
`;
