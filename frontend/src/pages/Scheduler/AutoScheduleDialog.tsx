import {
  Button,
  Dialog,
  Form,
  FormRow,
  InputDatetime,
  InputInteger,
  InputSwitch,
  Select,
} from '@components';
import { DateTime } from 'luxon';
import { useMemo, useState } from 'react';

import nebula from '@/nebula';

export interface AutoScheduleOptions {
  mode: 'movies' | 'series';
  date: string; // YYYY-MM-DD
  days: number;
  moviesFolder: number;
  commercialsFolder: number | null;
  commercialsPerMovie: number;
  midrollIntervalMinutes: number;
  midrollCommercials: number;
  replace: boolean;
  shuffle: boolean;
  autoExtend: boolean;
}

interface AutoScheduleDialogProps {
  title: React.ReactNode;
  defaultDate: string;
  handleConfirm: (options: AutoScheduleOptions) => void;
  handleCancel: () => void;
}

const normalise = (value: string) =>
  value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();

function guessFolder(
  folders: Array<{ id: number; name: string }>,
  patterns: RegExp[]
): number | null {
  for (const folder of folders) {
    const name = normalise(folder.name);
    if (patterns.some((pattern) => pattern.test(name))) return folder.id;
  }
  return null;
}

const AutoScheduleDialog = ({
  title,
  defaultDate,
  handleConfirm,
  handleCancel,
}: AutoScheduleDialogProps) => {
  const folders = useMemo(
    () =>
      (nebula.settings?.folders ?? []).map((folder) => ({
        id: folder.id,
        name: folder.name,
      })),
    []
  );

  const initialMovies = useMemo(
    () =>
      guessFolder(folders, [/movie/, /film/, /pelicula/]) ??
      folders.find((folder) => folder.id === 1)?.id ??
      folders[0]?.id ??
      null,
    [folders]
  );
  const initialCommercials = useMemo(
    () =>
      guessFolder(folders, [
        /commercial/,
        /comercial/,
        /anuncio/,
        /publicidad/,
        /advert/,
      ]),
    [folders]
  );

  const [mode, setMode] = useState<'movies' | 'series'>('movies');
  const [dateValue, setDateValue] = useState(() =>
    DateTime.fromISO(defaultDate).toSeconds()
  );
  const [days, setDays] = useState<number | null>(7);
  const [moviesFolder, setMoviesFolder] = useState<number | null>(initialMovies);
  const [commercialsFolder, setCommercialsFolder] = useState<number | null>(
    initialCommercials
  );
  const [commercialsPerMovie, setCommercialsPerMovie] = useState<number | null>(
    initialCommercials ? 4 : 0
  );
  const [midrollIntervalMinutes, setMidrollIntervalMinutes] = useState<number | null>(
    0
  );
  const [midrollCommercials, setMidrollCommercials] = useState<number | null>(1);
  const [shuffle, setShuffle] = useState(true);
  const [replace, setReplace] = useState(false);
  const [autoExtend, setAutoExtend] = useState(true);

  const folderOptions = useMemo(
    () => folders.map((folder) => ({ value: String(folder.id), title: folder.name })),
    [folders]
  );
  const commercialOptions = useMemo(
    () => [{ value: '0', title: 'Sin comerciales' }, ...folderOptions],
    [folderOptions]
  );

  const hasCommercials = commercialsFolder !== null;
  const adsPerMovie = hasCommercials ? (commercialsPerMovie ?? 0) : 0;
  const midrollInterval = hasCommercials ? (midrollIntervalMinutes ?? 0) : 0;
  // Al activar el corte se emite al menos 1 anuncio y como mucho 2.
  const midrollAds = hasCommercials ? (midrollCommercials ?? 1) : 1;
  // The dialogs' integer inputs are empty (null) when the user clears them.
  const validDays = days !== null && days >= 1 && days <= 31;
  const validDate = dateValue > 0;
  const validAds = adsPerMovie >= 0 && adsPerMovie <= 30;
  const validMidroll =
    midrollInterval >= 0 &&
    midrollInterval <= 240 &&
    (midrollInterval === 0 || (midrollAds >= 1 && midrollAds <= 2));
  const canConfirm =
    validDays && validDate && validAds && validMidroll && moviesFolder !== null;

  const onConfirm = () => {
    if (!canConfirm || moviesFolder === null || days === null) return;
    handleConfirm({
      mode,
      date: DateTime.fromSeconds(dateValue).toFormat('yyyy-MM-dd'),
      days,
      moviesFolder,
      commercialsFolder,
      commercialsPerMovie: adsPerMovie,
      midrollIntervalMinutes: midrollInterval,
      midrollCommercials: midrollAds,
      replace,
      shuffle: mode === 'movies' ? shuffle : false,
      autoExtend,
    });
  };

  const footer = (
    <>
      <Button
        onClick={handleCancel}
        label="Cancelar"
        icon="close"
        hlColor="var(--color-red)"
      />
      <Button
        onClick={onConfirm}
        label="Generar parrilla"
        icon="auto_awesome"
        hlColor="var(--color-green)"
        disabled={!canConfirm}
      />
    </>
  );

  return (
    <Dialog
      onHide={handleCancel}
      header={title}
      footer={footer}
      style={{ width: '680px', maxWidth: '92vw' }}
    >
      <Form>
        <p style={{ marginTop: 0, opacity: 0.85 }}>
          {mode === 'movies' ? (
            <>
              Rellena la programación con bloques de <strong>una película</strong> y sus{' '}
              <strong>comerciales</strong>, uno detrás de otro. La parrilla empieza a la
              hora de inicio del día del canal (si la fecha ya pasó, empieza ahora).
            </>
          ) : (
            <>
              Rellena la programación con bloques de <strong>un episodio</strong> y sus{' '}
              <strong>comerciales</strong>. Se usan los episodios que tengan el campo{' '}
              <strong>Serie</strong> (y Season/Episode para ordenarlos), en orden de
              serie, temporada y episodio.
            </>
          )}
        </p>
        <FormRow
          title="Qué programar"
          tooltip="Películas: se barajan. Series: episodios en orden de Serie → temporada → episodio."
        >
          <Select
            options={[
              { value: 'movies', title: 'Películas' },
              { value: 'series', title: 'Series' },
            ]}
            value={mode}
            onChange={(value) => {
              setMode(value === 'series' ? 'series' : 'movies');
            }}
          />
        </FormRow>
        <FormRow title="Empezar desde">
          <InputDatetime
            mode="date"
            className=""
            placeholder="aaaa-mm-dd"
            value={dateValue}
            onChange={setDateValue}
          />
        </FormRow>
        <FormRow
          title="Días a programar"
          tooltip="Cuántos días se cubren en cada generación (1 a 31)."
        >
          <InputInteger value={days} min={1} max={31} onChange={setDays} />
        </FormRow>
        <FormRow
          title={mode === 'series' ? 'Episodios' : 'Películas'}
          tooltip={
            mode === 'series'
              ? 'Carpeta con episodios Online que tengan el campo Serie. Si tienen Season y Episode, se ordenan por temporada y episodio.'
              : 'Carpeta con películas ya analizadas (estado Online).'
          }
        >
          <Select
            options={folderOptions}
            value={moviesFolder === null ? null : String(moviesFolder)}
            onChange={(value) => {
              setMoviesFolder(value === null ? null : Number(value));
            }}
          />
        </FormRow>
        <FormRow
          title="Comerciales"
          tooltip="Carpeta con comerciales ya analizados (estado Online)."
        >
          <Select
            options={commercialOptions}
            value={hasCommercials ? String(commercialsFolder) : '0'}
            onChange={(value) => {
              if (value === null || value === '0') {
                setCommercialsFolder(null);
              } else {
                setCommercialsFolder(Number(value));
                if ((commercialsPerMovie ?? 0) === 0) setCommercialsPerMovie(4);
              }
            }}
          />
        </FormRow>
        {hasCommercials && (
          <>
            <FormRow
              title={
                mode === 'series'
                  ? 'Comerciales por episodio'
                  : 'Comerciales por película'
              }
              tooltip={
                mode === 'series'
                  ? 'Cuántos comerciales van en la tanda al final de cada episodio.'
                  : 'Cuántos comerciales van en la tanda al final de cada película.'
              }
            >
              <InputInteger
                value={commercialsPerMovie}
                min={0}
                max={30}
                onChange={setCommercialsPerMovie}
              />
            </FormRow>
            <FormRow
              title="Corte comercial cada (min)"
              tooltip="Inserta un corte con comerciales dentro de la película o serie cada N minutos (0 = desactivado). Aparte mantiene la tanda del final."
            >
              <InputInteger
                value={midrollIntervalMinutes}
                min={0}
                max={240}
                onChange={setMidrollIntervalMinutes}
              />
            </FormRow>
            {midrollInterval > 0 && (
              <FormRow
                title="Anuncios por corte"
                tooltip="Cuántos comerciales de la carpeta se reproducen en cada corte intermedio (1 a 2)."
              >
                <InputInteger
                  value={midrollCommercials}
                  min={1}
                  max={2}
                  onChange={setMidrollCommercials}
                />
              </FormRow>
            )}
          </>
        )}
        {mode === 'movies' && (
          <FormRow
            title="Barajar el orden"
            tooltip="Mezcla las películas; si lo apagas, siguen el orden de la biblioteca."
          >
            <InputSwitch value={shuffle} onChange={setShuffle} />
          </FormRow>
        )}
        <FormRow
          title="Sustituir lo ya programado en ese rango"
          tooltip="Sin esto, si hay eventos en el rango no se toca nada."
        >
          <InputSwitch value={replace} onChange={setReplace} />
        </FormRow>
        <FormRow
          title="Mantener la parrilla siempre programada"
          tooltip="Añade más bloques automáticamente antes de que se acabe lo programado. Para quitar el piloto automático, genera otra parrilla con esta opción apagada."
        >
          <InputSwitch value={autoExtend} onChange={setAutoExtend} />
        </FormRow>
      </Form>
    </Dialog>
  );
};

export default AutoScheduleDialog;
