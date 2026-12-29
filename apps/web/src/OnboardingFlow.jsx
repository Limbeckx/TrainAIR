import { useEffect, useRef, useState } from 'react';
import { GOALS } from './ChooseGoal';
import { PlanCalendar } from './PlanCalendar';
import { SavedPlansView } from './SavedPlansView';
import {
  getPlanVersion,
  getSavedPlan,
  nowTimestamp,
  postOnboardingSubmission,
  schedulePilot,
} from './pilotApi';

export const DEFAULT_PLAN_START_DATE = '2027-01-04';
const LAST_PLAN_KEY = 'trainair.lastPlanId';

function newUuid() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (character) => {
    const random = Math.floor(Math.random() * 16);
    const value = character === 'x' ? random : (random % 4) + 8;
    return value.toString(16);
  });
}

function browserStorage() {
  if (typeof window === 'undefined') return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export const SYNTHETIC_RIDER = {
  rider_id: '11111111-1111-4111-8111-111111111111',
  email: 'sam.example@example.test',
};

export const IMPORTED_VALUES = {
  display_name: 'Sam Example',
  email: SYNTHETIC_RIDER.email,
  goal_type: 'raise_ftp',
  duration_weeks: 8,
  event_date: '',
  event_distance_kilometers: '',
  event_elevation_meters: '',
  event_ambition: '',
  rides_per_week: '3',
  longest_ride_kilometers: '60',
  structured_experience: 'Some structured rides',
  sensors: 'power',
  indoor_setup: true,
  ftp_watts: '250',
  ftp_source: 'Synthetic field test',
  ftp_method: '20-minute test',
  ftp_date: '2026-12-20',
  heart_rate_bpm: '165',
  weight_kilograms: '75',
  terrain: 'Road',
  availability_minutes: {
    mon: '60',
    tue: '0',
    wed: '60',
    thu: '0',
    fri: '0',
    sat: '120',
    sun: '60',
  },
  long_ride_day: 'sat',
  max_sessions_per_week: '4',
  preference: 'outdoor',
  availability_notes: '',
};

const DAYS = [
  ['mon', 'Monday'],
  ['tue', 'Tuesday'],
  ['wed', 'Wednesday'],
  ['thu', 'Thursday'],
  ['fri', 'Friday'],
  ['sat', 'Saturday'],
  ['sun', 'Sunday'],
];

export const STRUCTURED_EXPERIENCE_OPTIONS = [
  'New to structured training',
  'Some structured rides',
  'Experienced with structured training',
];

function minutesToHoursInput(minutes) {
  const hours = Number(minutes) / 60;
  if (!Number.isFinite(hours) || hours <= 0) return '';
  return String(Number(hours.toFixed(2)));
}

function dailyHoursToMinutes(value) {
  if (typeof value !== 'string' || value.trim() === '') return null;
  const hours = Number(value);
  if (!Number.isFinite(hours) || hours <= 0 || hours > 24) return null;
  const minutes = hours * 60;
  if (Math.abs(minutes - Math.round(minutes)) > 1e-9) return null;
  return Math.round(minutes);
}

function formatHours(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return '0';
  return String(Number(number.toFixed(2)));
}

function initialDailyAvailability() {
  return Object.fromEntries(DAYS.map(([day]) => {
    const minutes = Number(IMPORTED_VALUES.availability_minutes[day]);
    return [day, {
      enabled: minutes > 0,
      hours: minutesToHoursInput(minutes),
    }];
  }));
}

export const SUBMISSION_CONSTANTS = {
  import_source: 'synthetic_demo_import',
  imported_at: '2026-12-26T10:05:00Z',
};

function toNumber(value) {
  return Number(value);
}

const STEP_TITLES = {
  profile: 'Profile & eligibility',
  goal: 'Choose your goal',
  riding: 'Getting the basics in',
  effort: 'Effort & equipment',
  review: 'Review & confirm',
  complete: 'Onboarding complete',
  calendar: 'Scheduling calendar',
};

function isValidIsoDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const parsed = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

function normalizeImported() {
  const event = IMPORTED_VALUES.event_date === '' ? {} : {
    event_date: IMPORTED_VALUES.event_date,
    event_distance_kilometers: toNumber(IMPORTED_VALUES.event_distance_kilometers),
    event_elevation_meters: toNumber(IMPORTED_VALUES.event_elevation_meters),
    event_ambition: IMPORTED_VALUES.event_ambition,
  };
  const ftp = IMPORTED_VALUES.ftp_watts === '' ? {} : {
    ftp_watts: toNumber(IMPORTED_VALUES.ftp_watts),
    ftp_source: IMPORTED_VALUES.ftp_source,
    ftp_method: IMPORTED_VALUES.ftp_method,
    ftp_date: IMPORTED_VALUES.ftp_date,
  };
  const heartRate = IMPORTED_VALUES.heart_rate_bpm === '' ? {} : {
    heart_rate_bpm: toNumber(IMPORTED_VALUES.heart_rate_bpm),
  };
  const weight = IMPORTED_VALUES.weight_kilograms === '' ? {} : {
    weight_kilograms: toNumber(IMPORTED_VALUES.weight_kilograms),
  };
  return {
    display_name: IMPORTED_VALUES.display_name,
    email: IMPORTED_VALUES.email,
    goal_type: IMPORTED_VALUES.goal_type,
    duration_weeks: IMPORTED_VALUES.duration_weeks,
    ...event,
    rides_per_week: toNumber(IMPORTED_VALUES.rides_per_week),
    longest_ride_kilometers: toNumber(IMPORTED_VALUES.longest_ride_kilometers),
    structured_experience: IMPORTED_VALUES.structured_experience,
    sensors: IMPORTED_VALUES.sensors === 'none' ? [] : [IMPORTED_VALUES.sensors],
    indoor_setup: IMPORTED_VALUES.indoor_setup,
    ...ftp,
    ...heartRate,
    ...weight,
    terrain: IMPORTED_VALUES.terrain,
    availability_minutes: Object.fromEntries(
      DAYS.map(([day]) => [day, toNumber(IMPORTED_VALUES.availability_minutes[day])]),
    ),
    long_ride_day: IMPORTED_VALUES.long_ride_day,
    max_sessions_per_week: toNumber(IMPORTED_VALUES.max_sessions_per_week),
    preference: IMPORTED_VALUES.preference,
    availability_notes: IMPORTED_VALUES.availability_notes,
  };
}

export function OnboardingFlow({ onConfirm = () => {} }) {
  const [step, setStep] = useState('profile');
  const [displayName, setDisplayName] = useState(IMPORTED_VALUES.display_name);
  const [isAdult, setIsAdult] = useState(false);
  const [goalType, setGoalType] = useState(IMPORTED_VALUES.goal_type);
  const [durationWeeks, setDurationWeeks] = useState(IMPORTED_VALUES.duration_weeks);
  const [eventDate, setEventDate] = useState(IMPORTED_VALUES.event_date);
  const [eventDistance, setEventDistance] = useState(IMPORTED_VALUES.event_distance_kilometers);
  const [eventElevation, setEventElevation] = useState(IMPORTED_VALUES.event_elevation_meters);
  const [eventAmbition, setEventAmbition] = useState(IMPORTED_VALUES.event_ambition);
  const [dailyAvailability, setDailyAvailability] = useState(initialDailyAvailability);
  const [ridesPerWeek, setRidesPerWeek] = useState(IMPORTED_VALUES.rides_per_week);
  const [longestRide, setLongestRide] = useState(IMPORTED_VALUES.longest_ride_kilometers);
  const [structuredExperience, setStructuredExperience] = useState(IMPORTED_VALUES.structured_experience);
  const [sensor, setSensor] = useState(IMPORTED_VALUES.sensors);
  const [indoorSetup, setIndoorSetup] = useState(IMPORTED_VALUES.indoor_setup);
  const [ftpWatts, setFtpWatts] = useState(IMPORTED_VALUES.ftp_watts);
  const [ftpSource, setFtpSource] = useState(IMPORTED_VALUES.ftp_source);
  const [ftpMethod, setFtpMethod] = useState(IMPORTED_VALUES.ftp_method);
  const [ftpDate, setFtpDate] = useState(IMPORTED_VALUES.ftp_date);
  const [heartRate, setHeartRate] = useState(IMPORTED_VALUES.heart_rate_bpm);
  const [weight, setWeight] = useState(IMPORTED_VALUES.weight_kilograms);
  const [terrain, setTerrain] = useState(IMPORTED_VALUES.terrain);
  const [longRideDay, setLongRideDay] = useState(IMPORTED_VALUES.long_ride_day);
  const [maxSessions, setMaxSessions] = useState(IMPORTED_VALUES.max_sessions_per_week);
  const [preference, setPreference] = useState(IMPORTED_VALUES.preference);
  const [availabilityNotes, setAvailabilityNotes] = useState(IMPORTED_VALUES.availability_notes);
  const [planStartDate, setPlanStartDate] = useState(DEFAULT_PLAN_START_DATE);
  const [blockedDates, setBlockedDates] = useState([]);
  const [planRequest, setPlanRequest] = useState(null);
  const [confirmed, setConfirmed] = useState(false);
  const [completed, setCompleted] = useState(null);
  const [error, setError] = useState('');
  const [savingOnboarding, setSavingOnboarding] = useState(false);
  const [submissionMeta, setSubmissionMeta] = useState(null);
  const [savedPlan, setSavedPlan] = useState(null);
  const [currentVersion, setCurrentVersion] = useState(null);
  const [sessionFeedback, setSessionFeedback] = useState([]);
  const [calendarInitialState, setCalendarInitialState] = useState(null);
  const [adjustingPlan, setAdjustingPlan] = useState(null);
  const [changeReason, setChangeReason] = useState('');
  const [showPlans, setShowPlans] = useState(false);
  const [restoreLoading, setRestoreLoading] = useState(false);
  const [restoreError, setRestoreError] = useState('');
  const [restoreNonce, setRestoreNonce] = useState(0);
  const [returningFromPlans, setReturningFromPlans] = useState(false);
  const [returnError, setReturnError] = useState('');
  const headingRef = useRef(null);

  useEffect(() => {
    headingRef.current?.focus();
  }, [step, showPlans, restoreLoading, restoreError]);

  function applySavedVersion(planSummary, version, feedback = []) {
    const request = version.planning_request || {};
    const submission = version.onboarding_submission || {};
    const imported = { ...(submission.imported_values || {}) };
    const corrections = submission.rider_corrections || {};
    for (const key of corrections.removed_fields || []) delete imported[key];
    for (const [key, value] of Object.entries(corrections)) {
      if (key !== 'removed_fields' && key !== 'adult_confirmed') imported[key] = value;
    }
    setDisplayName(typeof imported.display_name === 'string' && imported.display_name
      ? imported.display_name
      : IMPORTED_VALUES.display_name);
    setIsAdult(true);
    setGoalType(imported.goal_type || IMPORTED_VALUES.goal_type);
    setDurationWeeks(imported.duration_weeks != null
      ? Number(imported.duration_weeks)
      : IMPORTED_VALUES.duration_weeks);
    setEventDate(imported.event_date || '');
    setEventDistance(imported.event_distance_kilometers != null ? String(imported.event_distance_kilometers) : '');
    setEventElevation(imported.event_elevation_meters != null ? String(imported.event_elevation_meters) : '');
    setEventAmbition(imported.event_ambition || '');
    const targets = request.soft_preferences?.weekday_targets || {};
    setDailyAvailability(Object.fromEntries(DAYS.map(([day]) => {
      const minutes = Number(targets[day] ?? 0);
      return [day, { enabled: minutes > 0, hours: minutesToHoursInput(minutes) }];
    })));
    setRidesPerWeek(imported.rides_per_week != null ? String(imported.rides_per_week) : IMPORTED_VALUES.rides_per_week);
    setLongestRide(imported.longest_ride_kilometers != null
      ? String(imported.longest_ride_kilometers)
      : IMPORTED_VALUES.longest_ride_kilometers);
    setStructuredExperience(
      request.structured_experience
        || imported.structured_experience
        || IMPORTED_VALUES.structured_experience,
    );
    const sensors = Array.isArray(imported.sensors) ? imported.sensors : [];
    setSensor(sensors.length > 0 ? String(sensors[0]) : 'none');
    setIndoorSetup(Boolean(
      request.hard_constraints?.equipment_capabilities?.indoor_setup
        ?? imported.indoor_setup
        ?? true,
    ));
    setFtpWatts(imported.ftp_watts != null ? String(imported.ftp_watts) : '');
    setFtpSource(imported.ftp_source != null ? String(imported.ftp_source) : '');
    setFtpMethod(imported.ftp_method != null ? String(imported.ftp_method) : '');
    setFtpDate(imported.ftp_date != null ? String(imported.ftp_date) : '');
    setHeartRate(imported.heart_rate_bpm != null ? String(imported.heart_rate_bpm) : '');
    setWeight(imported.weight_kilograms != null ? String(imported.weight_kilograms) : '');
    setTerrain(imported.terrain || IMPORTED_VALUES.terrain);
    setLongRideDay(
      request.hard_constraints?.long_ride_day
        || imported.long_ride_day
        || IMPORTED_VALUES.long_ride_day,
    );
    setMaxSessions(String(
      request.hard_constraints?.max_sessions_per_week
        ?? imported.max_sessions_per_week
        ?? IMPORTED_VALUES.max_sessions_per_week,
    ));
    const storedPreference = request.soft_preferences?.indoor_outdoor_preference
      || imported.preference
      || IMPORTED_VALUES.preference;
    setPreference(storedPreference === 'no_preference' ? 'either' : storedPreference);
    setAvailabilityNotes('');
    setPlanStartDate(request.plan_start_date || DEFAULT_PLAN_START_DATE);
    setBlockedDates((request.hard_constraints?.blocked_dates || []).map((range) => ({ ...range })));
    setSubmissionMeta({ submission_id: submission.submission_id, confirmed_at: submission.confirmed_at });
    setCompleted(submission);
    setConfirmed(false);
    setSavedPlan(planSummary);
    setCurrentVersion(version);
    setSessionFeedback(Array.isArray(feedback) ? feedback : []);
  }

  useEffect(() => {
    const storage = browserStorage();
    const lastPlanId = storage?.getItem(LAST_PLAN_KEY);
    if (!lastPlanId) {
      setRestoreLoading(false);
      return undefined;
    }
    let active = true;
    setRestoreLoading(true);
    setRestoreError('');
    getSavedPlan(lastPlanId)
      .then((payload) => {
        if (!active) return;
        applySavedVersion(payload.plan, payload.current_version, payload.session_feedback || []);
        setPlanRequest(payload.current_version.planning_request);
        setCalendarInitialState({
          plan: payload.plan,
          version: payload.current_version,
          readOnly: false,
          sessionFeedback: payload.session_feedback || [],
          generation: payload.latest_generation ?? null,
          karooExports: payload.karoo_exports || [],
        });
        setStep('calendar');
      })
      .catch((requestError) => {
        if (!active) return;
        if (requestError.code === 'plan_not_found' && storage) {
          storage.removeItem(LAST_PLAN_KEY);
        } else {
          setRestoreError(requestError.message || 'Unable to load the saved plan.');
        }
      })
      .finally(() => {
        if (active) setRestoreLoading(false);
      });
    return () => { active = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [restoreNonce]);

  function handlePlanSaved(planSummary, version, feedback, generation, karooExports) {
    if (!planSummary) return;
    setSavedPlan(planSummary);
    const nextVersion = version || currentVersion;
    const nextFeedback = Array.isArray(feedback) ? feedback : sessionFeedback;
    if (version) setCurrentVersion(version);
    if (Array.isArray(feedback)) setSessionFeedback(feedback);
    if (nextVersion) {
      setCalendarInitialState((current) => {
        // A read-only historical snapshot is never promoted by a save callback.
        if (current?.readOnly) return current;
        return {
          plan: planSummary,
          version: nextVersion,
          readOnly: false,
          sessionFeedback: nextFeedback,
          generation: generation !== undefined ? generation : (current?.generation ?? null),
          karooExports: karooExports !== undefined ? karooExports : (current?.karooExports ?? []),
        };
      });
    }
    const storage = browserStorage();
    if (storage) {
      try {
        storage.setItem(LAST_PLAN_KEY, planSummary.plan_id);
      } catch {
        // localStorage may be unavailable; saved plans remain accessible from the API list.
      }
    }
  }

  async function openSavedPlan(planId) {
    const payload = await getSavedPlan(planId);
    applySavedVersion(payload.plan, payload.current_version, payload.session_feedback || []);
    setPlanRequest(payload.current_version.planning_request);
    setCalendarInitialState({
      plan: payload.plan,
      version: payload.current_version,
      readOnly: false,
      sessionFeedback: payload.session_feedback || [],
      generation: payload.latest_generation ?? null,
      karooExports: payload.karoo_exports || [],
    });
    setAdjustingPlan(null);
    setChangeReason('');
    setShowPlans(false);
    setStep('calendar');
    const storage = browserStorage();
    if (storage) {
      try {
        storage.setItem(LAST_PLAN_KEY, payload.plan.plan_id);
      } catch {
        // ignore storage failure
      }
    }
  }

  async function openSavedVersion(planId, versionNumber) {
    const payload = await getPlanVersion(planId, versionNumber);
    const readOnly = payload.read_only !== undefined
      ? Boolean(payload.read_only)
      : Number(versionNumber) !== Number(payload.plan.current_version_number);
    applySavedVersion(payload.plan, payload.version, payload.session_feedback || []);
    setPlanRequest(payload.version.planning_request);
    setCalendarInitialState({
      plan: payload.plan,
      version: payload.version,
      readOnly,
      sessionFeedback: payload.session_feedback || [],
      generation: payload.latest_generation ?? null,
      karooExports: payload.karoo_exports || [],
    });
    setAdjustingPlan(null);
    setChangeReason('');
    setShowPlans(false);
    setStep('calendar');
  }

  async function backToCurrentPlan() {
    if (!savedPlan) {
      setCalendarInitialState(null);
      return;
    }
    try {
      const payload = await getSavedPlan(savedPlan.plan_id);
      applySavedVersion(payload.plan, payload.current_version, payload.session_feedback || []);
      setPlanRequest(payload.current_version.planning_request);
      setCalendarInitialState({
        plan: payload.plan,
        version: payload.current_version,
        readOnly: false,
        sessionFeedback: payload.session_feedback || [],
        generation: payload.latest_generation ?? null,
        karooExports: payload.karoo_exports || [],
      });
      setStep('calendar');
    } catch (requestError) {
      setError(requestError.message || 'Unable to load the current plan version.');
    }
  }

  async function handleBackFromPlans() {
    // Saved plans can also be opened from onboarding or the Adjust inputs form.
    // In those steps Back only closes the list so unsaved form values and the
    // adjustment context (adjustingPlan/changeReason) stay intact.
    if (step !== 'calendar') {
      setShowPlans(false);
      return;
    }
    if (!savedPlan?.plan_id) {
      setShowPlans(false);
      return;
    }
    setReturningFromPlans(true);
    setReturnError('');
    try {
      // Always refresh from the API before remounting PlanCalendar so it uses the
      // latest revision and rider-decision snapshot (including after reading an
      // earlier read-only version).
      const payload = await getSavedPlan(savedPlan.plan_id);
      applySavedVersion(payload.plan, payload.current_version, payload.session_feedback || []);
      setPlanRequest(payload.current_version.planning_request);
      setCalendarInitialState({
        plan: payload.plan,
        version: payload.current_version,
        readOnly: false,
        sessionFeedback: payload.session_feedback || [],
        generation: payload.latest_generation ?? null,
        karooExports: payload.karoo_exports || [],
      });
      setAdjustingPlan(null);
      setChangeReason('');
      setShowPlans(false);
    } catch (requestError) {
      setReturnError(requestError.message || 'Unable to load the current plan version.');
    } finally {
      setReturningFromPlans(false);
    }
  }

  function handleShowPlans() {
    if (step === 'calendar' && (!savedPlan || !currentVersion)) return;
    setReturnError('');
    setError('');
    setShowPlans(true);
  }

  useEffect(() => {
    setConfirmed(false);
  }, [
    displayName, isAdult, goalType, durationWeeks, eventDate, eventDistance, eventElevation,
    eventAmbition, dailyAvailability, ridesPerWeek, longestRide, structuredExperience,
    sensor, indoorSetup, ftpWatts, ftpSource, ftpMethod, ftpDate, heartRate, weight,
    terrain, longRideDay, maxSessions, preference, availabilityNotes,
    planStartDate, blockedDates, step,
  ]);

  function handleProfileSubmit(event) {
    event.preventDefault();
    if (!displayName.trim()) {
      setError('Enter a display name before continuing.');
      return;
    }
    if (!isAdult) {
      setError('Confirm you are 18 or older to continue.');
      return;
    }
    setError('');
    setStep('goal');
  }

  function handleGoalSubmit(event) {
    event.preventDefault();
    if (goalType === 'event') {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(eventDate)) {
        setError('Enter the event date before continuing.');
        return;
      }
      if (!isNonNegativeNumber(eventDistance) || !isNonNegativeNumber(eventElevation)) {
        setError('Enter the event distance and elevation as zero or more.');
        return;
      }
    }
    setError('');
    setStep('riding');
  }

  function isNonNegativeNumber(value) {
    return value !== '' && Number.isFinite(Number(value)) && Number(value) >= 0;
  }

  function updateDayAvailability(day, field, value) {
    setDailyAvailability((current) => ({
      ...current,
      [day]: { ...current[day], [field]: value },
    }));
  }

  function weeklyAvailabilityTotal() {
    return DAYS.reduce((total, [day]) => {
      const row = dailyAvailability[day];
      if (!row.enabled) return total;
      const hours = Number(row.hours);
      return Number.isFinite(hours) && hours > 0 ? total + hours : total;
    }, 0);
  }

  function longRideDayIsAvailable(day) {
    const row = dailyAvailability[day];
    return Boolean(row?.enabled) && dailyHoursToMinutes(row.hours) !== null;
  }

  function handleRidingSubmit(event) {
    event.preventDefault();
    if (!DAYS.some(([day]) => dailyAvailability[day].enabled)) {
      setError('Select at least one available day and enter positive hours.');
      return;
    }
    if (DAYS.some(([day]) => dailyAvailability[day].enabled && dailyHoursToMinutes(dailyAvailability[day].hours) === null)) {
      setError('Enter positive hours for every checked day (whole minutes only).');
      return;
    }
    if (!Number.isInteger(Number(ridesPerWeek)) || !isNonNegativeNumber(ridesPerWeek)) {
      setError('Enter rides per week as a whole number, zero or more.');
      return;
    }
    if (!isNonNegativeNumber(longestRide)) {
      setError('Enter the longest recent ride as zero or more kilometres.');
      return;
    }
    if (!STRUCTURED_EXPERIENCE_OPTIONS.includes(structuredExperience)) {
      setError('Choose a structured training experience level.');
      return;
    }
    if (!isValidIsoDate(planStartDate)) {
      setError('Enter a valid plan start date as YYYY-MM-DD before continuing.');
      return;
    }
    if (blockedDates.some((range) => (
      !isValidIsoDate(range.start_date)
      || !isValidIsoDate(range.end_date)
      || range.start_date > range.end_date
    ))) {
      setError('Enter each blocked date range with valid start and end dates, with start on or before end.');
      return;
    }
    const sessions = Number(maxSessions);
    if (maxSessions === '' || !Number.isInteger(sessions) || sessions < 1 || sessions > 7) {
      setError('Enter max sessions per week as a whole number from 1 to 7.');
      return;
    }
    if (!longRideDayIsAvailable(longRideDay)) {
      setError('Choose a long-ride day that is available with positive hours.');
      return;
    }
    setError('');
    setStep('effort');
  }

  function handleEffortSubmit(event) {
    event.preventDefault();
    if (ftpWatts !== '') {
      if (!Number.isFinite(Number(ftpWatts)) || Number(ftpWatts) <= 0) {
        setError('Enter FTP watts as a positive number, or leave it blank if unknown.');
        return;
      }
      if (!ftpSource.trim()) {
        setError('Enter the FTP source when FTP watts are provided.');
        return;
      }
      if (!ftpMethod.trim()) {
        setError('Enter the FTP method when FTP watts are provided.');
        return;
      }
      if (!/^\d{4}-\d{2}-\d{2}$/.test(ftpDate)) {
        setError('Enter a valid FTP date as YYYY-MM-DD.');
        return;
      }
    }
    if (heartRate !== '' && (!Number.isInteger(Number(heartRate)) || Number(heartRate) <= 0)) {
      setError('Enter heart rate as a positive whole number, or leave it blank.');
      return;
    }
    if (weight !== '' && (!Number.isFinite(Number(weight)) || Number(weight) <= 0)) {
      setError('Enter weight as a positive number, or leave it blank.');
      return;
    }
    setError('');
    setStep('review');
  }

  function addBlockedDateRange() {
    setBlockedDates((current) => [...current, { start_date: '', end_date: '' }]);
  }

  function updateBlockedDate(index, field, value) {
    setBlockedDates((current) => current.map((range, rangeIndex) => (
      rangeIndex === index ? { ...range, [field]: value } : range
    )));
  }

  function removeBlockedDateRange(index) {
    setBlockedDates((current) => current.filter((_, rangeIndex) => rangeIndex !== index));
  }

  function buildSubmission() {
    const importedValues = normalizeImported();
    const currentValues = {
      display_name: displayName,
      email: IMPORTED_VALUES.email,
      goal_type: goalType,
      rides_per_week: toNumber(ridesPerWeek),
      longest_ride_kilometers: toNumber(longestRide),
      structured_experience: structuredExperience,
      sensors: sensor === 'none' ? [] : [sensor],
      indoor_setup: indoorSetup,
      terrain,
      availability_minutes: Object.fromEntries(
        DAYS.map(([day]) => [
          day,
          dailyAvailability[day].enabled ? dailyHoursToMinutes(dailyAvailability[day].hours) : 0,
        ]),
      ),
      long_ride_day: longRideDay,
      max_sessions_per_week: toNumber(maxSessions),
      preference,
      availability_notes: availabilityNotes,
    };
    if (goalType === 'event') {
      currentValues.event_date = eventDate;
      currentValues.event_distance_kilometers = toNumber(eventDistance);
      currentValues.event_elevation_meters = toNumber(eventElevation);
      if (eventAmbition !== '') currentValues.event_ambition = eventAmbition;
    } else {
      currentValues.duration_weeks = toNumber(durationWeeks);
    }
    if (heartRate !== '') currentValues.heart_rate_bpm = toNumber(heartRate);
    if (weight !== '') currentValues.weight_kilograms = toNumber(weight);
    if (ftpWatts !== '') {
      currentValues.ftp_watts = toNumber(ftpWatts);
      currentValues.ftp_source = ftpSource;
      currentValues.ftp_method = ftpMethod;
      currentValues.ftp_date = ftpDate;
    }

    const riderCorrections = {};
    const removedFields = [];
    for (const key of Object.keys(importedValues)) {
      if (!(key in currentValues)) removedFields.push(key);
    }
    for (const [key, value] of Object.entries(currentValues)) {
      if (JSON.stringify(value) !== JSON.stringify(importedValues[key])) {
        riderCorrections[key] = value;
      }
    }
    if (removedFields.length > 0) riderCorrections.removed_fields = removedFields.sort();
    riderCorrections.adult_confirmed = true;

    return {
      rider_id: SYNTHETIC_RIDER.rider_id,
      submission_id: newUuid(),
      import_sources: [
        { source: SUBMISSION_CONSTANTS.import_source, imported_at: SUBMISSION_CONSTANTS.imported_at },
      ],
      imported_values: importedValues,
      rider_corrections: riderCorrections,
      submission_status: 'confirmed',
      confirmed_at: nowTimestamp(),
    };
  }

  function buildPlanningRequest(sourceSubmissionId = null) {
    const preferenceValue = preference === 'either' ? 'no_preference' : preference;
    const sourceId = sourceSubmissionId
      || submissionMeta?.submission_id
      || completed?.submission_id;
    return {
      contract_version: '0.4.0',
      request_id: newUuid(),
      rider_id: SYNTHETIC_RIDER.rider_id,
      source_submission_id: sourceId,
      confirmed_at: nowTimestamp(),
      confirmed_by_rider: true,
      plan_start_date: planStartDate,
      structured_experience: structuredExperience,
      hard_constraints: {
        blocked_dates: blockedDates.map((range) => ({
          start_date: range.start_date,
          end_date: range.end_date,
        })),
        long_ride_day: longRideDay,
        max_sessions_per_week: toNumber(maxSessions),
        equipment_capabilities: {
          indoor_setup: indoorSetup,
        },
      },
      soft_preferences: {
        weekday_targets: Object.fromEntries(
          DAYS.map(([day]) => [
            day,
            dailyAvailability[day].enabled ? dailyHoursToMinutes(dailyAvailability[day].hours) : 0,
          ]),
        ),
        indoor_outdoor_preference: preferenceValue,
      },
    };
  }

  async function handleConfirm() {
    if (!confirmed) {
      setError('Confirm these onboarding details before completing.');
      return;
    }
    if (adjustingPlan && !changeReason.trim()) {
      setError('Enter a change reason before creating a new version.');
      return;
    }
    if (savingOnboarding) return;
    const provisional = buildSubmission();
    setError('');
    setSavingOnboarding(true);
    try {
      const saved = await postOnboardingSubmission(provisional);
      const submission = {
        ...provisional,
        submission_id: saved.submission_id,
        confirmed_at: saved.confirmed_at,
      };
      setSubmissionMeta(saved);
      setCompleted(submission);
      if (adjustingPlan) {
        const request = buildPlanningRequest(saved.submission_id);
        const payload = await schedulePilot(request, { confirmations: [] }, {
          planId: adjustingPlan.plan.plan_id,
          expectedRevision: adjustingPlan.plan.revision,
          expectedVersion: adjustingPlan.plan.current_version_number,
          changeReason: changeReason.trim(),
        });
        setSavedPlan(payload.plan);
        setCurrentVersion(payload.current_version);
        setSessionFeedback(payload.session_feedback || []);
        const storage = browserStorage();
        if (storage) {
          try {
            storage.setItem(LAST_PLAN_KEY, payload.plan.plan_id);
          } catch {
            // localStorage may be unavailable; saved plans remain accessible from the API list.
          }
        }
        setPlanRequest(request);
        setCalendarInitialState({
          plan: payload.plan,
          version: payload.current_version,
          readOnly: false,
          sessionFeedback: payload.session_feedback || [],
          generation: payload.latest_generation ?? null,
          karooExports: payload.karoo_exports || [],
        });
        setAdjustingPlan(null);
        setChangeReason('');
        setStep('calendar');
      } else {
        setPlanRequest(null);
        setCalendarInitialState(null);
        setStep('complete');
      }
      onConfirm(submission);
    } catch (requestError) {
      setError(requestError.message || 'Unable to save the onboarding submission.');
    } finally {
      setSavingOnboarding(false);
    }
  }

  function handleOpenCalendar() {
    if (goalType !== 'raise_ftp' || toNumber(durationWeeks) !== 8) {
      setError('The local scheduling calendar currently supports only the 8-week Raise FTP fixture.');
      return;
    }
    if (!completed?.submission_id && !submissionMeta?.submission_id) {
      setError('Confirm onboarding before opening the scheduling calendar.');
      return;
    }
    setError('');
    setPlanRequest(buildPlanningRequest(completed?.submission_id || submissionMeta?.submission_id));
    setCalendarInitialState(null);
    setAdjustingPlan(null);
    setStep('calendar');
  }

  function handleAdjustCalendarInputs() {
    setError('');
    setChangeReason('');
    if (savedPlan && currentVersion) {
      setAdjustingPlan({ plan: savedPlan, version: currentVersion });
      setCalendarInitialState(null);
    }
    setPlanRequest(null);
    setStep('riding');
  }

  return (
    <main className="app-shell">
      <header className="app-header">
        <div>
          <strong className="brand">TrainAIR</strong>
          <span className="muted">Onboarding prototype</span>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="secondary"
            onClick={handleShowPlans}
            disabled={step === 'calendar' && !savedPlan}
          >
            Saved plans
          </button>
          <div className="rider-chip" aria-label="Synthetic rider">
            <span aria-hidden="true">SE</span>
            <span>{displayName}</span>
          </div>
        </div>
      </header>

      <p className="sr-only" aria-live="polite">Step: {STEP_TITLES[step]}</p>

      <section className="goal-layout">
        {restoreLoading && (
          <div className="goal-copy">
            <p className="eyebrow">Saved plans · Local SQLite storage</p>
            <h1 ref={headingRef} tabIndex="-1">Loading saved plan…</h1>
            <p role="status">Loading saved plan from local storage…</p>
          </div>
        )}

        {!restoreLoading && restoreError && (
          <div className="goal-copy">
            <p className="eyebrow">Saved plans · Local SQLite storage</p>
            <h1 ref={headingRef} tabIndex="-1">Unable to load saved plan</h1>
            <div role="alert" className="error-box">
              <p>Unable to load saved plan.</p>
              <p>{restoreError}</p>
            </div>
            <div className="form-footer">
              <button type="button" onClick={() => setRestoreNonce((value) => value + 1)}>Retry loading saved plan</button>
              <button
                type="button"
                className="secondary"
                onClick={() => {
                  const storage = browserStorage();
                  if (storage) storage.removeItem(LAST_PLAN_KEY);
                  setRestoreError('');
                }}
              >
                Start new onboarding
              </button>
            </div>
          </div>
        )}

        {!restoreLoading && !restoreError && showPlans && (
          <SavedPlansView
            onBack={handleBackFromPlans}
            onOpenPlan={openSavedPlan}
            onOpenVersion={openSavedVersion}
            returning={returningFromPlans}
            returnError={returnError}
          />
        )}

        {!restoreLoading && !restoreError && !showPlans && (
          <>
        {step === 'profile' && (
          <div className="goal-copy">
            <p className="eyebrow">Step 1 of 5 · Synthetic rider</p>
            <h1 ref={headingRef} tabIndex="-1">Profile &amp; eligibility</h1>
            <p className="lede">Imported synthetic sample — confirm or correct it before continuing.</p>
            <p className="synthetic-email">{IMPORTED_VALUES.email}</p>
            <form onSubmit={handleProfileSubmit} noValidate>
              <div className="field-group">
                <label htmlFor="display-name">Display name</label>
                <input
                  id="display-name"
                  value={displayName}
                  onChange={(event) => setDisplayName(event.target.value)}
                />
              </div>
              <div className="field-group">
                <label htmlFor="email">Email</label>
                <input id="email" value={IMPORTED_VALUES.email} readOnly />
                <p className="helper">Synthetic email stays read-only in this prototype.</p>
              </div>
              <label className="check-row">
                <input
                  type="checkbox"
                  checked={isAdult}
                  onChange={(event) => setIsAdult(event.target.checked)}
                />
                I am 18 or older
              </label>
              {error && <p role="alert" className="error">{error}</p>}
              <div className="form-footer">
                <p className="helper">No account is created and no data leaves this browser.</p>
                <button type="submit">Continue</button>
              </div>
            </form>
          </div>
        )}

        {step === 'goal' && (
          <div className="goal-copy">
            <p className="eyebrow">Step 2 of 5 · Synthetic rider</p>
            <h1 ref={headingRef} tabIndex="-1">Choose your goal</h1>
            <p className="lede">Pick a target. Non-event goals also need a plan length.</p>
            <form onSubmit={handleGoalSubmit} noValidate>
              <fieldset className="choice-group">
                <legend>Choose your training goal</legend>
                <div className="goal-list">
                  {GOALS.map((item) => (
                    <label key={item.id} className={`goal-option ${goalType === item.id ? 'selected' : ''}`}>
                      <input
                        type="radio"
                        name="goal"
                        value={item.id}
                        aria-label={`goal: ${item.label}`}
                        checked={goalType === item.id}
                        onChange={() => setGoalType(item.id)}
                      />
                      <span>
                        <strong>{item.label}</strong>
                        <small>{item.detail}</small>
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>

              {goalType === 'event' ? (
                <fieldset className="choice-group">
                  <legend>Event details</legend>
                  <div className="field-grid">
                    <div className="field-group">
                      <label htmlFor="event-date">Event date</label>
                      <input id="event-date" type="date" value={eventDate} onChange={(event) => setEventDate(event.target.value)} />
                    </div>
                    <div className="field-group">
                      <label htmlFor="event-distance">Distance (km)</label>
                      <input id="event-distance" type="number" min="0" value={eventDistance} onChange={(event) => setEventDistance(event.target.value)} />
                    </div>
                    <div className="field-group">
                      <label htmlFor="event-elevation">Elevation (m)</label>
                      <input id="event-elevation" type="number" min="0" value={eventElevation} onChange={(event) => setEventElevation(event.target.value)} />
                    </div>
                    <div className="field-group full">
                      <label htmlFor="event-ambition">Ambition</label>
                      <input
                        id="event-ambition"
                        value={eventAmbition}
                        placeholder="Optional ambition"
                        onChange={(event) => setEventAmbition(event.target.value)}
                      />
                    </div>
                  </div>
                </fieldset>
              ) : (
                <fieldset className="choice-group duration-group" aria-label="Plan duration">
                  <legend>Choose a duration</legend>
                  <p className="helper">For non-event goals only</p>
                  <div className="duration-list">
                    {[8, 12].map((option) => (
                      <label key={option} className="duration-option">
                        <input
                          type="radio"
                          name="duration"
                          value={option}
                          checked={durationWeeks === option}
                          onChange={() => setDurationWeeks(option)}
                        />
                        {option} weeks
                      </label>
                    ))}
                  </div>
                </fieldset>
              )}

              {error && <p role="alert" className="error">{error}</p>}
              <div className="form-footer">
                <button type="button" className="secondary" onClick={() => { setError(''); setStep('profile'); }}>Back</button>
                <button type="submit">Continue</button>
              </div>
            </form>
          </div>
        )}

        {step === 'riding' && (
          <div className="goal-copy">
            <p className="eyebrow">Step 3 of 5 · Synthetic rider</p>
            <h1 ref={headingRef} tabIndex="-1">Getting the basics in</h1>
            <p className="lede">Confirm your weekly availability, riding history and the day-level plan basics.</p>
            <form onSubmit={handleRidingSubmit} noValidate>
              <fieldset className="choice-group daily-availability" aria-label="Daily availability">
                <legend>Daily availability</legend>
                <p className="helper">
                  Check each day you can train and enter positive hours. Unchecked days are unavailable.
                </p>
                <div className="daily-availability-list">
                  {DAYS.map(([day, label]) => (
                    <div key={day} className="daily-availability-row">
                      <label className="check-row availability-check">
                        <input
                          type="checkbox"
                          aria-label={`${label} available`}
                          checked={dailyAvailability[day].enabled}
                          onChange={(event) => updateDayAvailability(day, 'enabled', event.target.checked)}
                        />
                        {label}
                      </label>
                      <div className="field-group">
                        <label htmlFor={`availability-${day}-hours`}>{label} hours</label>
                        <input
                          id={`availability-${day}-hours`}
                          type="number"
                          min="0"
                          max="24"
                          step="0.25"
                          value={dailyAvailability[day].hours}
                          onChange={(event) => updateDayAvailability(day, 'hours', event.target.value)}
                        />
                      </div>
                    </div>
                  ))}
                </div>
                <p className="weekly-total" aria-live="polite">
                  Calculated weekly total: <strong>{formatHours(weeklyAvailabilityTotal())} hours</strong>
                </p>
              </fieldset>
              <div className="field-grid">
                <div className="field-group">
                  <label htmlFor="rides-per-week">Rides per week</label>
                  <input id="rides-per-week" type="number" min="0" step="1" value={ridesPerWeek} onChange={(event) => setRidesPerWeek(event.target.value)} />
                </div>
                <div className="field-group">
                  <label htmlFor="longest-ride">Longest recent ride (km)</label>
                  <input id="longest-ride" type="number" min="0" step="1" value={longestRide} onChange={(event) => setLongestRide(event.target.value)} />
                </div>
                <div className="field-group">
                  <label htmlFor="structured-experience">Structured training experience</label>
                  <select
                    id="structured-experience"
                    value={structuredExperience}
                    onChange={(event) => setStructuredExperience(event.target.value)}
                  >
                    {STRUCTURED_EXPERIENCE_OPTIONS.map((option) => (
                      <option key={option} value={option}>{option}</option>
                    ))}
                  </select>
                </div>
              </div>
              <fieldset className="choice-group" aria-label="Plan basics">
                <legend>Plan basics</legend>
                <div className="field-grid">
                  <div className="field-group">
                    <label htmlFor="long-ride-day">Preferred long-ride day</label>
                    <select
                      id="long-ride-day"
                      value={longRideDay}
                      aria-describedby={longRideDayIsAvailable(longRideDay) ? undefined : 'long-ride-day-hint'}
                      onChange={(event) => setLongRideDay(event.target.value)}
                    >
                      {DAYS.map(([value, label]) => {
                        const available = longRideDayIsAvailable(value);
                        return (
                          <option key={value} value={value} disabled={!available}>
                            {available ? label : `${label} (unavailable)`}
                          </option>
                        );
                      })}
                    </select>
                    {!longRideDayIsAvailable(longRideDay) && (
                      <p id="long-ride-day-hint" className="helper field-warning" role="status">
                        Choose an available day with positive hours for your long ride.
                      </p>
                    )}
                  </div>
                  <div className="field-group">
                    <label htmlFor="plan-start-date">Plan start date</label>
                    <input
                      id="plan-start-date"
                      type="date"
                      value={planStartDate}
                      onChange={(event) => setPlanStartDate(event.target.value)}
                    />
                    <p className="helper">Civil date for week 1, day 1. Plans are scheduled by day, not clock time.</p>
                  </div>
                  <div className="field-group">
                    <label htmlFor="max-sessions">Max sessions per week</label>
                    <input id="max-sessions" type="number" min="1" max="7" value={maxSessions} onChange={(event) => setMaxSessions(event.target.value)} />
                  </div>
                  <div className="field-group">
                    <label htmlFor="preference">Indoor or outdoor preference</label>
                    <select id="preference" value={preference} onChange={(event) => setPreference(event.target.value)}>
                      <option value="outdoor">Outdoor</option>
                      <option value="indoor">Indoor</option>
                      <option value="either">Either</option>
                    </select>
                  </div>
                </div>
              </fieldset>
              <fieldset className="choice-group" aria-label="Calendar planning inputs">
                <legend>Blocked dates</legend>
                <p className="helper">Blocked dates are inclusive. Add a range only when dates are unavailable.</p>
                <div className="blocked-dates-header">
                  <span />
                  <button type="button" className="secondary" onClick={addBlockedDateRange}>
                    Add blocked date range
                  </button>
                </div>
                {blockedDates.length === 0 && <p className="helper">No blocked dates.</p>}
                {blockedDates.map((range, index) => (
                  <fieldset key={index} className="blocked-range" aria-label={`Blocked date range ${index + 1}`}>
                    <div className="field-grid">
                      <div className="field-group">
                        <label htmlFor={`blocked-start-${index}`}>Blocked start date {index + 1}</label>
                        <input
                          id={`blocked-start-${index}`}
                          type="date"
                          value={range.start_date}
                          onChange={(event) => updateBlockedDate(index, 'start_date', event.target.value)}
                        />
                      </div>
                      <div className="field-group">
                        <label htmlFor={`blocked-end-${index}`}>Blocked end date {index + 1}</label>
                        <input
                          id={`blocked-end-${index}`}
                          type="date"
                          value={range.end_date}
                          onChange={(event) => updateBlockedDate(index, 'end_date', event.target.value)}
                        />
                      </div>
                    </div>
                    <button
                      type="button"
                      className="secondary"
                      aria-label={`Remove blocked date ${index + 1}`}
                      onClick={() => removeBlockedDateRange(index)}
                    >
                      Remove
                    </button>
                  </fieldset>
                ))}
              </fieldset>
              <div className="field-group">
                <label htmlFor="availability-notes">Rider-only notes (optional; not saved to plan history or sent to scheduler)</label>
                <textarea id="availability-notes" rows="2" value={availabilityNotes} onChange={(event) => setAvailabilityNotes(event.target.value)} />
              </div>
              {error && <p role="alert" className="error">{error}</p>}
              <div className="form-footer">
                <button type="button" className="secondary" onClick={() => { setError(''); setStep('goal'); }}>Back</button>
                <button type="submit">Continue</button>
              </div>
            </form>
          </div>
        )}

        {step === 'effort' && (
          <div className="goal-copy">
            <p className="eyebrow">Step 4 of 5 · Synthetic rider</p>
            <h1 ref={headingRef} tabIndex="-1">Effort &amp; equipment</h1>
            <p className="lede">Imported synthetic sample — choose what you can measure and correct your metrics.</p>
            <form onSubmit={handleEffortSubmit} noValidate>
              <fieldset className="choice-group" aria-label="Effort measurement">
                <legend>What can you measure?</legend>
                <div className="duration-list">
                  {[
                    ['power', 'Power meter'],
                    ['heart_rate', 'Heart-rate sensor'],
                    ['cadence', 'Cadence sensor'],
                    ['none', 'No sensors'],
                  ].map(([value, label]) => (
                    <label key={value} className="duration-option">
                      <input type="radio" name="sensors" value={value} checked={sensor === value} onChange={() => setSensor(value)} />
                      {label}
                    </label>
                  ))}
                </div>
              </fieldset>
              <label className="check-row">
                <input type="checkbox" checked={indoorSetup} onChange={(event) => setIndoorSetup(event.target.checked)} />
                Indoor trainer available
              </label>
              <div className="field-grid">
                <div className="field-group">
                  <label htmlFor="ftp-watts">FTP watts</label>
                  <input id="ftp-watts" type="number" min="1" value={ftpWatts} onChange={(event) => setFtpWatts(event.target.value)} />
                </div>
                <div className="field-group">
                  <label htmlFor="ftp-source">FTP source</label>
                  <input id="ftp-source" value={ftpSource} onChange={(event) => setFtpSource(event.target.value)} />
                </div>
                <div className="field-group">
                  <label htmlFor="ftp-method">FTP method</label>
                  <input id="ftp-method" value={ftpMethod} onChange={(event) => setFtpMethod(event.target.value)} />
                </div>
                <div className="field-group">
                  <label htmlFor="ftp-date">FTP date</label>
                  <input id="ftp-date" type="date" value={ftpDate} onChange={(event) => setFtpDate(event.target.value)} />
                </div>
                <div className="field-group">
                  <label htmlFor="heart-rate">Heart rate (bpm)</label>
                  <input id="heart-rate" type="number" min="1" value={heartRate} onChange={(event) => setHeartRate(event.target.value)} />
                </div>
                <div className="field-group">
                  <label htmlFor="weight">Weight (kg)</label>
                  <input id="weight" type="number" min="1" step="0.1" value={weight} onChange={(event) => setWeight(event.target.value)} />
                </div>
                <div className="field-group">
                  <label htmlFor="terrain">Terrain</label>
                  <input id="terrain" value={terrain} onChange={(event) => setTerrain(event.target.value)} />
                </div>
              </div>
              <p className="helper">Leave FTP blank if you do not know it. Source, method and date are required only when FTP watts are entered.</p>
              {error && <p role="alert" className="error">{error}</p>}
              <div className="form-footer">
                <button type="button" className="secondary" onClick={() => { setError(''); setStep('riding'); }}>Back</button>
                <button type="submit">Continue</button>
              </div>
            </form>
          </div>
        )}

        {step === 'review' && (
          <div className="goal-copy">
            <p className="eyebrow">Step 5 of 5 · Synthetic rider</p>
            <h1 ref={headingRef} tabIndex="-1">Review &amp; confirm</h1>
            <p className="lede">Check the imported values and your corrections before confirming.</p>
            <p className="helper">
              Imported values stay untouched; changed or added values go to corrections, and cleared
              imported values are listed in <code>removed_fields</code>.
            </p>

            <section className="review-section" aria-labelledby="review-profile">
              <h2 id="review-profile">Profile</h2>
              <dl className="review-grid">
                <div><dt>Display name</dt><dd>{displayName}</dd></div>
                <div><dt>Email</dt><dd>{IMPORTED_VALUES.email}</dd></div>
                <div><dt>Adults only</dt><dd>18+ confirmed</dd></div>
              </dl>
            </section>

            <section className="review-section" aria-labelledby="review-goal">
              <h2 id="review-goal">Goal</h2>
              <dl className="review-grid">
                <div><dt>Goal</dt><dd>{GOALS.find((goal) => goal.id === goalType)?.label}</dd></div>
                <div><dt>Plan length</dt><dd>{goalType === 'event' ? `Event on ${eventDate}` : `${durationWeeks} weeks`}</dd></div>
                {goalType === 'event' && (
                  <>
                    <div><dt>Event distance</dt><dd>{eventDistance} km</dd></div>
                    <div><dt>Event elevation</dt><dd>{eventElevation} m</dd></div>
                  </>
                )}
              </dl>
            </section>

            <section className="review-section" aria-labelledby="review-riding">
              <h2 id="review-riding">Getting the basics in</h2>
              <dl className="review-grid">
                <div><dt>Calculated weekly total</dt><dd>{formatHours(weeklyAvailabilityTotal())} hours</dd></div>
                {DAYS.map(([day, label]) => (
                  <div key={day}>
                    <dt>{label}</dt>
                    <dd>
                      {dailyAvailability[day].enabled
                        ? `${formatHours(dailyAvailability[day].hours)} hours`
                        : 'Unavailable'}
                    </dd>
                  </div>
                ))}
                <div><dt>Rides per week</dt><dd>{ridesPerWeek}</dd></div>
                <div><dt>Longest recent ride</dt><dd>{longestRide} km</dd></div>
                <div><dt>Structured training experience</dt><dd>{structuredExperience}</dd></div>
                <div><dt>Preferred long-ride day</dt><dd>{DAYS.find(([day]) => day === longRideDay)?.[1]}</dd></div>
                <div><dt>Plan start date</dt><dd>{planStartDate}</dd></div>
              </dl>
            </section>

            <section className="review-section" aria-labelledby="review-equipment">
              <h2 id="review-equipment">Effort &amp; equipment</h2>
              <dl className="review-grid">
                <div><dt>Effort measurement</dt><dd>{sensor === 'none' ? 'No sensors' : sensor.replace('_', ' ')}</dd></div>
                <div><dt>Indoor trainer</dt><dd>{indoorSetup ? 'Available' : 'Not available'}</dd></div>
                {ftpWatts === '' ? (
                  <div><dt>FTP</dt><dd>Unknown</dd></div>
                ) : (
                  <>
                    <div><dt>FTP</dt><dd>{ftpWatts} W</dd></div>
                    <div><dt>FTP source</dt><dd>{ftpSource}</dd></div>
                    <div><dt>FTP method</dt><dd>{ftpMethod}</dd></div>
                    <div><dt>FTP date</dt><dd>{ftpDate}</dd></div>
                  </>
                )}
                <div><dt>Heart rate</dt><dd>{heartRate === '' ? 'Unknown' : `${heartRate} bpm`}</dd></div>
                <div><dt>Weight</dt><dd>{weight === '' ? 'Unknown' : `${weight} kg`}</dd></div>
                <div><dt>Terrain</dt><dd>{terrain || 'Not provided'}</dd></div>
              </dl>
            </section>

            <section className="review-section" aria-labelledby="review-scheduling">
              <h2 id="review-scheduling">Scheduling basics</h2>
              <dl className="review-grid">
                <div><dt>Max sessions per week</dt><dd>{maxSessions}</dd></div>
                <div><dt>Indoor or outdoor preference</dt><dd>{preference}</dd></div>
                <div>
                  <dt>Blocked dates</dt>
                  <dd>
                    {blockedDates.length === 0
                      ? 'None'
                      : blockedDates.map((range) => `${range.start_date} to ${range.end_date}`).join(', ')}
                  </dd>
                </div>
                <div><dt>Rider-only notes</dt><dd>{availabilityNotes || 'None'}</dd></div>
              </dl>
            </section>

            {adjustingPlan && (
              <div className="field-group">
                <label htmlFor="change-reason">Change reason</label>
                <input
                  id="change-reason"
                  value={changeReason}
                  placeholder="Why are you adjusting this plan?"
                  onChange={(event) => setChangeReason(event.target.value)}
                />
                <p className="helper">
                  Required to create a new plan version. Version {adjustingPlan.plan.current_version_number} is retained unchanged.
                </p>
              </div>
            )}

            <p className="note">
              Safety screening is not implemented in this prototype. Qualified review is required before
              release; no clinical screening wording is collected or shown here.
            </p>

            <label className="check-row">
              <input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} />
              I confirm these onboarding details are correct
            </label>
            {savingOnboarding && <p role="status">Saving onboarding submission…</p>}
            {error && <p role="alert" className="error">{error}</p>}
            <div className="form-footer">
              <button type="button" className="secondary" disabled={savingOnboarding} onClick={() => { setError(''); setStep('effort'); }}>Back</button>
              <button type="button" disabled={savingOnboarding} onClick={handleConfirm}>
                {savingOnboarding
                  ? 'Saving…'
                  : (adjustingPlan ? 'Confirm adjustment and create new version' : 'Confirm onboarding')}
              </button>
            </div>
          </div>
        )}

        {step === 'complete' && completed && (
          <div className="goal-copy">
            <p className="eyebrow">Onboarding confirmed · Synthetic rider</p>
            <h1 ref={headingRef} tabIndex="-1">Onboarding complete</h1>
            <p className="lede">
              Your confirmed onboarding submission was saved through the local API. Opening the calendar
              creates a saved plan version from this actual submission.
            </p>
            <p className="helper">
              Goal: {GOALS.find((goal) => goal.id === goalType)?.label} ·{' '}
              {goalType === 'event' ? `Event on ${eventDate}` : `${durationWeeks} weeks`} · Status:{' '}
              {completed.submission_status} · Submission: <strong>{completed.submission_id}</strong> · Confirmed:{' '}
              {completed.confirmed_at}
            </p>
            <details className="submission-preview">
              <summary>Onboarding submission preview</summary>
              <pre aria-label="Onboarding submission JSON">{JSON.stringify(completed, null, 2)}</pre>
            </details>
            {error && <p role="alert" className="error">{error}</p>}
            <div className="form-footer">
              <button type="button" onClick={handleOpenCalendar}>Open scheduling calendar</button>
            </div>
            <p className="helper">
              The calendar saves and loads plans in local SQLite storage through the local JSON API on 127.0.0.1.
              Reloading the page or restarting the API restores the same saved plan.
            </p>
          </div>
        )}

        {step === 'calendar' && (planRequest || calendarInitialState) && (
          <PlanCalendar
            key={`${calendarInitialState?.plan?.plan_id || 'new'}-${calendarInitialState?.version?.version_id || 'initial'}-${calendarInitialState?.readOnly ? 'ro' : 'rw'}`}
            planRequest={calendarInitialState?.version?.planning_request || planRequest}
            headingRef={headingRef}
            onAdjust={handleAdjustCalendarInputs}
            initialState={calendarInitialState}
            readOnly={Boolean(calendarInitialState?.readOnly)}
            onPlanSaved={handlePlanSaved}
            onBackToCurrent={calendarInitialState?.readOnly ? backToCurrentPlan : null}
          />
        )}
          </>
        )}
      </section>
    </main>
  );
}
