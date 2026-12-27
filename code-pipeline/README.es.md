# code-pipeline

Skills para el camino de un cambio, desde el working tree hasta una versión
publicada. Las etapas locales son rápidas, y las pesadas corren en el pull
request.

![Las etapas de code-pipeline y la skill de cada una](pipeline.svg)

## Etapas

| Etapa   | Dónde                     | Skills                                                                                                                                                                                                                                                |
| ------- | ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Checks  | pre-commit y pull request | [linters](../plugins/linters/), [readable-docstrings](readable-docstrings/), [readable-markdowns](readable-markdowns/), [install-test-guardrails](install-test-guardrails/), [install-pr-agent](install-pr-agent/), [second-opinion](second-opinion/) |
| Commit  | local                     | [install-gitflow](install-gitflow/), [commit](commit/)                                                                                                                                                                                                |
| Release | `main`                    | [release](release/)                                                                                                                                                                                                                                   |
| Deploy  | hosting                   | [install-firebase](install-firebase/)                                                                                                                                                                                                                 |

## Checks

Tres pasos revisan un cambio, del más barato y objetivo al más subjetivo. Los
pasos 1 y 2 dan una respuesta clara: un problema es un defecto a corregir. El
paso 3 solo aconseja, y el usuario decide.

| Paso             | Corre                     | Skill                                                                                                                  | Resultado                    | Revisa                             |
| ---------------- | ------------------------- | ---------------------------------------------------------------------------------------------------------------------- | ---------------------------- | ---------------------------------- |
| 1 Lenguaje       | pre-commit                | [linters](../plugins/linters/), [readable-docstrings](readable-docstrings/), [readable-markdowns](readable-markdowns/) | arregla y reporta            | Ruff, Pyright strict, Prettier     |
| 2 Tests          | pre-commit y pull request | [install-test-guardrails](install-test-guardrails/)                                                                    | bloquea el commit o el merge | test linter, tests, mutation score |
| 3 Second opinion | pull request              | [second-opinion](second-opinion/)                                                                                      | consejo                      | revisión escéptica del diff        |

### Paso 1: Lenguaje (pre-commit)

El plugin `linters` formatea y lintea los archivos de un repo, y revisa los
tipos de Python en modo strict. También corre después de cada archivo que
escribe el agente, así los problemas vuelven enseguida. El hook de pre-commit
lo corre en modo check, que no reescribe nada y falla si un archivo necesita
formato. `/readable-docstrings` re-wrappea los docstrings, comentarios y código
modificados que pasan las 80 columnas, y `/readable-markdowns` hace lo mismo
con Markdown.

### Paso 2: Tests (pre-commit y pull request)

`/install-test-guardrails` prepara un repo para que los tests débiles no pasen.
El hook de pre-commit corre el test linter y los tests. Cada pull request corre
mutation testing, que cambia el código a propósito y espera que los tests
fallen. El score tiene que quedar sobre un piso.

### Paso 3: Second opinion (pull request)

Un reviewer de IA lee el pull request y lo comenta: diseños más simples,
comportamiento que el cambio puede romper, tests que pasarían con basura.
Ejemplos son PR Agent, que [install-pr-agent](install-pr-agent/) agrega a un
repo, y CodeRabbit. `/second-opinion` hace el mismo tipo de revisión sobre los
cambios sin commitear. Lista los archivos primero, y los archivos secretos nunca
se envían.
