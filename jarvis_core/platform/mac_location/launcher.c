// Starter der Hilfs-App "Jarvis Standort": liest ../Resources/python und ../Resources/script
// und startet dort den Python-Interpreter (macOS ordnet die Ortungsfreigabe dem App-Bundle zu).
// Universal bauen (im Ordner mac_location):
//   clang -O2 -arch arm64 -arch x86_64 -o launcher launcher.c
#include <mach-o/dyld.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <libgen.h>

static int read_line(const char *path, char *buf, size_t n) {
  FILE *f = fopen(path, "r");
  if (!f) return -1;
  if (!fgets(buf, (int)n, f)) { fclose(f); return -1; }
  fclose(f);
  buf[strcspn(buf, "\r\n")] = 0;
  return buf[0] ? 0 : -1;
}

int main(int argc, char **argv) {
  char exe[PATH_MAX], real[PATH_MAX], pfile[PATH_MAX + 32], sfile[PATH_MAX + 32];
  char python[PATH_MAX], script[PATH_MAX];
  uint32_t size = sizeof(exe);
  if (_NSGetExecutablePath(exe, &size) != 0 || !realpath(exe, real)) return 2;
  char *dir = dirname(real);  // .../Contents/MacOS
  snprintf(pfile, sizeof(pfile), "%s/../Resources/python", dir);
  snprintf(sfile, sizeof(sfile), "%s/../Resources/script", dir);
  if (read_line(pfile, python, sizeof(python)) || read_line(sfile, script, sizeof(script))) return 3;
  char **args = calloc((size_t)argc + 3, sizeof(char *));
  if (!args) return 4;
  int k = 0;
  args[k++] = python;
  args[k++] = "-u";
  args[k++] = script;
  for (int i = 1; i < argc; i++) args[k++] = argv[i];
  args[k] = NULL;
  execv(python, args);
  return 1;
}
