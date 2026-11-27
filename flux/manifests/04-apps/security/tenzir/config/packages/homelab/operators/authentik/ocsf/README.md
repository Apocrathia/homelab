# authentik OCSF map

> **Navigation**: [← authentik operators](../README.md)

[`map.tql`](./map.tql): authentik event -> OCSF. Logins and logouts map
to Authentication, account mutations to Account Change, every other
action to the Base Event fallback (class 0; it INSERTs as a class-0
row like every other mapped event).
