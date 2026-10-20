import { Categoria, Movimiento } from '../../../core/api/tipos';
import { PaginasMovimientos } from '../interfaces/movimientos.models';

/**
 * Copia de las páginas con la categoría de UN movimiento cambiada (inmutable: TanStack compara referencias).
 * Para la actualización optimista de la lista (módulo 80): la fila cambia antes de que responda la API.
 */
export function conCategoria(
  datos: PaginasMovimientos | undefined,
  id: number,
  categoria: Categoria | null,
): PaginasMovimientos | undefined {
  if (!datos) return datos;
  return {
    ...datos,
    pages: datos.pages.map((pagina) => ({
      ...pagina,
      results: pagina.results.map((m) =>
        m.id === id
          ? {
              ...m,
              categoria: categoria?.id ?? null,
              categoria_nombre: categoria?.nombre ?? null,
              categoria_color: categoria?.color ?? null,
            }
          : m,
      ),
    })),
  };
}

/** Copia de las páginas con UN movimiento sustituido por el que devuelve la API (con su versión nueva). */
export function conMovimiento(
  datos: PaginasMovimientos | undefined,
  movimiento: Movimiento,
): PaginasMovimientos | undefined {
  if (!datos) return datos;
  return {
    ...datos,
    pages: datos.pages.map((pagina) => ({
      ...pagina,
      results: pagina.results.map((m) => (m.id === movimiento.id ? movimiento : m)),
    })),
  };
}
