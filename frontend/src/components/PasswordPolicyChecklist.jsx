/* eslint-disable react/prop-types */
import { CheckCircle2, Circle } from 'lucide-react';
import { evaluatePasswordPolicy } from '../utils/validation';

const PasswordPolicyChecklist = ({ password }) => {
  const policy = evaluatePasswordPolicy(password);
  const hasInput = Boolean(password && password.length > 0);

  const items = [
    { key: 'length', label: '8–64 karakter uzunluğunda', ok: policy.lengthValid },
    { key: 'upper', label: 'En az 1 büyük harf (A-Z)', ok: policy.hasUpper },
    { key: 'lower', label: 'En az 1 küçük harf (a-z)', ok: policy.hasLower },
    { key: 'digit', label: 'En az 1 rakam (0-9)', ok: policy.hasDigit },
    { key: 'special', label: 'En az 1 özel karakter (!@#$%^&*._-)', ok: policy.hasSpecial },
  ];

  return (
    <ul className="mt-2.5 space-y-1.5 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
      {items.map((item) => (
        <li
          key={item.key}
          className={`flex items-center gap-2 font-medium transition-colors ${
            item.ok
              ? 'text-emerald-700'
              : hasInput
                ? 'text-rose-600'
                : 'text-slate-500'
          }`}
        >
          {item.ok ? (
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
          ) : (
            <Circle className="h-3.5 w-3.5 shrink-0 text-slate-400" />
          )}
          <span>{item.label}</span>
        </li>
      ))}
    </ul>
  );
};

export default PasswordPolicyChecklist;
