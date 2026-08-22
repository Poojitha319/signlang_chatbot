// Central API base URL for the backend.
//
// Override at run/build time, e.g.:
//   flutter run --dart-define=API_BASE_URL=http://192.168.1.20:8000
//
// Defaults to 10.0.2.2, which is how the Android emulator reaches the host
// machine's localhost. For a physical device, pass your PC's LAN IP.
const String kApiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://10.0.2.2:8000',
);
