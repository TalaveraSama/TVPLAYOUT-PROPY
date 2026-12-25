import DateNav from '@containers/DateNav';
import { useDialog } from '@features/Dialogs';
import { DateTime } from 'luxon';
import React, { useState, useMemo } from 'react';

import ApplySchedulingTemplate from './ApplySchedulingTemplate';
import type { AutoScheduleOptions } from './AutoScheduleDialog';
import { createTitle } from './utils';

import { Navbar, Button, Spacer } from '@/components';
import DraggableIcon from '@/containers/DraggableIcon';
import { useNebula } from '@/features/Nebula';
import nebula from '@/nebula';

const dragIcons = [
  {
    name: 'empty_event',
    tooltip: 'Empty event',
    icon: 'calendar_add_on',
    data: {
      type: 'event',
      title: 'Empty event',
    },
  },
];

interface SchedulerNavProps {
  setStartTime: (date: Date) => void;
  loadEvents: () => void;
  deleteUnaired: () => void;
  loading: boolean;
  setLoading: (loading: boolean) => void;
  onAutoSchedule: (options: AutoScheduleOptions) => void;
}

const SchedulerNav: React.FC<SchedulerNavProps> = ({
  setStartTime,
  loadEvents,
  deleteUnaired,
  loading,
  setLoading,
  onAutoSchedule,
}) => {
  const { setPageTitle, currentChannelId } = useNebula();
  const showDialog = useDialog();
  const [date, setDate] = useState<Date>();

  const channelConfig = useMemo(() => {
    if (currentChannelId === null) return undefined;
    return nebula.getPlayoutChannel(currentChannelId);
  }, [currentChannelId]);

  const onDateChange = (newDateVal: string) => {
    const [dsHH, dsMM] = channelConfig?.day_start || [7, 0];

    const newDateX = new Date(newDateVal);
    // add 12 hours to the date to avoid timezone issues
    const newDate = new Date(newDateX.getTime() + 12 * 60 * 60 * 1000);

    const dayOfWeek = newDate.getDay();
    const diff = newDate.getDate() - dayOfWeek + (dayOfWeek === 0 ? -6 : 1);
    const weekStart = new Date(newDate.setDate(diff));
    weekStart.setHours(dsHH, dsMM, 0, 0);

    const pageTitle = createTitle(weekStart, channelConfig?.name || 'Unknown channel');
    setPageTitle(pageTitle);

    setStartTime(weekStart);
    // Use the local week start. new Date('YYYY-MM-DD') is UTC midnight,
    // which is the previous day (and possibly week) west of UTC.
    setDate(weekStart);
  };

  const openAutoSchedule = () => {
    const defaultDate = date
      ? DateTime.fromJSDate(date).toFormat('yyyy-MM-dd')
      : DateTime.local().toFormat('yyyy-MM-dd');
    showDialog('autoSchedule', 'Parrilla 24/7', { defaultDate })
      .then((options) => {
        onAutoSchedule(options);
      })
      .catch(() => undefined);
  };

  return (
    <Navbar>
      <DateNav onChange={onDateChange} skipBy={7} />
      <Spacer />
      {dragIcons.map((icon, index) => (
        <DraggableIcon
          key={index}
          name={icon.name}
          icon={icon.icon}
          tooltip={icon.tooltip}
          data={icon.data}
        />
      ))}
      <Button
        icon="auto_awesome"
        label="Parrilla 24/7"
        onClick={openAutoSchedule}
        disabled={loading}
      />
      <ApplySchedulingTemplate
        loadEvents={loadEvents}
        date={date}
        loading={loading}
        setLoading={setLoading}
      />
      <Button
        icon="delete"
        label="Delete unaired"
        onClick={deleteUnaired}
        disabled={loading}
      />
    </Navbar>
  );
};

export default SchedulerNav;
