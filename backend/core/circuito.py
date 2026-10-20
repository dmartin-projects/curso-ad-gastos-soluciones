"""Circuit breaker compartido entre procesos (estado en la caché/Redis). Visto en el módulo 27."""

from django.core.cache import cache


class CircuitoAbierto(Exception):
    pass


class CircuitBreaker:
    """CLOSED → (umbral fallos seguidos) → OPEN → (enfriamiento) → HALF-OPEN: una sola llamada de prueba.

    El estado vive en la caché (Redis), así que lo comparten todos los procesos.
    """

    def __init__(self, nombre: str, umbral: int = 5, enfriamiento: int = 60):
        self.clave_fallos = f"cb:{nombre}:fallos"
        self.clave_abierto = f"cb:{nombre}:abierto"  # existe mientras está abierto (TTL)
        self.clave_por_probar = f"cb:{nombre}:por_probar"  # se abrió y aún no ha vuelto a cerrar
        self.clave_probando = f"cb:{nombre}:probando"  # la llamada de prueba en curso
        self.umbral, self.enfriamiento = umbral, enfriamiento

    @property
    def abierto(self) -> bool:
        return bool(cache.get(self.clave_abierto))

    def llamar(self, funcion, *args, **kwargs):
        if self.abierto:
            raise CircuitoAbierto(self.clave_abierto)
        semiabierto = bool(cache.get(self.clave_por_probar))
        # cache.add es atómico: de todas las llamadas que llegan a la vez, solo una prueba
        if semiabierto and not cache.add(self.clave_probando, True, timeout=self.enfriamiento):
            raise CircuitoAbierto(self.clave_probando)
        try:
            resultado = funcion(*args, **kwargs)
        except Exception:
            if semiabierto:
                self._abrir(self.enfriamiento)  # la prueba falla: abierto otra vez, sin esperar a `umbral` fallos
                raise
            cache.add(self.clave_fallos, 0, timeout=self.enfriamiento)  # crea el contador si no existe
            if cache.incr(self.clave_fallos) >= self.umbral:  # incremento atómico en Redis
                self._abrir(self.enfriamiento)
            raise
        if semiabierto:  # la prueba ha salido bien: cerrado
            cache.delete_many([self.clave_fallos, self.clave_por_probar, self.clave_probando])
        else:  # una llamada que empezó antes de abrirse no cierra nada: solo pone a cero los fallos
            cache.delete(self.clave_fallos)
        return resultado

    def _abrir(self, segundos: float) -> None:
        cache.set(self.clave_abierto, True, timeout=max(1, round(segundos)))
        cache.set(self.clave_por_probar, True, timeout=None)  # al caducar 'abierto': semiabierto
        cache.delete_many([self.clave_fallos, self.clave_probando])
