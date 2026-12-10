import { useCallback, useRef } from 'react';
import { createExperimentEvent } from '../services/AnalyticsApi';

const EXPERIMENT_CONTEXT_STORAGE_KEY = 'tomer_experiment_context';

export const getStoredExperimentContext = () => {
  try {
    const raw = sessionStorage.getItem(EXPERIMENT_CONTEXT_STORAGE_KEY);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
};

export const setStoredExperimentContext = (context) => {
  try {
    sessionStorage.setItem(EXPERIMENT_CONTEXT_STORAGE_KEY, JSON.stringify(context || {}));
  } catch {
    // Depolama kısıtlı ortamlarda sessizce devam edilir.
  }
};

/**
 * TÜBİTAK 2209-A zaman damgalı görev ve olay günlüğü kancası.
 * G1–G6 deney görevleri ve kritik yönetim adımlarını sunucuya kaydeder.
 */
export const useExperimentLogger = (defaults = {}) => {
  const startedAtRef = useRef(null);
  const activeTaskRef = useRef({});

  const resolveContext = useCallback(
    (overrides = {}) => {
      const stored = getStoredExperimentContext();
      return {
        participant_code:
          overrides.participantCode ??
          overrides.participant_code ??
          activeTaskRef.current.participantCode ??
          defaults.participantCode ??
          stored.participantCode ??
          '',
        task_code:
          overrides.taskCode ??
          overrides.task_code ??
          activeTaskRef.current.taskCode ??
          defaults.taskCode ??
          stored.taskCode ??
          '',
        condition:
          overrides.condition ??
          activeTaskRef.current.condition ??
          defaults.condition ??
          stored.condition ??
          'B',
        task_set:
          overrides.taskSet ??
          overrides.task_set ??
          activeTaskRef.current.taskSet ??
          defaults.taskSet ??
          stored.taskSet ??
          '',
      };
    },
    [defaults.condition, defaults.participantCode, defaults.taskCode, defaults.taskSet],
  );

  const startTask = useCallback((taskParams = {}) => {
    const startedAt = taskParams.startedAt || new Date().toISOString();
    startedAtRef.current = startedAt;
    activeTaskRef.current = { ...taskParams };
    return startedAt;
  }, []);

  const getStartedAt = useCallback(() => startedAtRef.current, []);

  const finishTask = useCallback(
    async ({
      actionType = 'TASK_COMPLETE',
      targetType = '',
      targetId = '',
      isSuccess = true,
      errorType = '',
      isTechnicalInterruption = false,
      preserveStart = false,
      metadata = {},
      ...overrides
    } = {}) => {
      const finishedAt = new Date().toISOString();
      const startedAt = overrides.startedAt || startedAtRef.current || finishedAt;
      const context = resolveContext(overrides);

      const payload = {
        ...context,
        action_type: actionType,
        target_type: targetType,
        target_id: targetId ? String(targetId) : '',
        started_at: startedAt,
        finished_at: finishedAt,
        is_success: Boolean(isSuccess),
        error_type: errorType || '',
        is_technical_interruption: Boolean(isTechnicalInterruption),
        metadata,
      };

      if (!preserveStart) {
        startedAtRef.current = null;
        activeTaskRef.current = {};
      }

      try {
        return await createExperimentEvent(payload);
      } catch (error) {
        console.error('Deney olay kaydı gönderilemedi:', error);
        return null;
      }
    },
    [resolveContext],
  );

  const logAction = useCallback(
    async ({
      actionType,
      targetType = '',
      targetId = '',
      isSuccess = true,
      errorType = '',
      isTechnicalInterruption = false,
      metadata = {},
      ...overrides
    }) => {
      const timestamp = new Date().toISOString();
      const context = resolveContext(overrides);

      try {
        return await createExperimentEvent({
          ...context,
          action_type: actionType,
          target_type: targetType,
          target_id: targetId ? String(targetId) : '',
          started_at: timestamp,
          finished_at: timestamp,
          is_success: Boolean(isSuccess),
          error_type: errorType || '',
          is_technical_interruption: Boolean(isTechnicalInterruption),
          metadata,
        });
      } catch (error) {
        console.error('Olay günlüğü kaydı başarısız:', error);
        return null;
      }
    },
    [resolveContext],
  );

  const markTechnicalInterruption = useCallback(
    (reason = 'TECHNICAL_INTERRUPTION', extra = {}) =>
      finishTask({
        actionType: 'TECHNICAL_INTERRUPTION',
        isSuccess: false,
        errorType: reason,
        isTechnicalInterruption: true,
        preserveStart: true,
        ...extra,
      }),
    [finishTask],
  );

  return {
    startTask,
    finishTask,
    logAction,
    markTechnicalInterruption,
    getStartedAt,
    resolveContext,
  };
};

export default useExperimentLogger;
