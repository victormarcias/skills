# code-pipeline

Skills para el camino de un cambio, desde el working tree hasta una versión
publicada. Los hooks son rápidos, y lo pesado corre en el pull request o a
mano.

![Las etapas de code-pipeline y la skill de cada una](pipeline.svg)

## Etapas

| Etapa   | Dónde                             | Skills                                                                                                                 |
| ------- | --------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Checks  | pre-commit, pull request y a mano | [linter](linter/), [addon mutation-testing](../addon/), [addon pr-agent](../addon/), [second-opinion](second-opinion/) |
| Commit  | local                             | [addon gitflow](../addon/), [commit](commit/)                                                                          |
| Release | `main`                            | [release](release/)                                                                                                    |
| Deploy  | hosting                           | [addon firebase](../addon/)                                                                                            |

## Checks

Tres pasos revisan un cambio, del más barato y objetivo al más subjetivo. Los
pasos 1 y 2 dan una respuesta clara: un problema es un defecto a corregir. El
paso 3 solo aconseja, y el usuario decide.

| Paso             | Corre        | Skill                               | Resultado            | Revisa                         |
| ---------------- | ------------ | ----------------------------------- | -------------------- | ------------------------------ |
| 1 Lenguaje       | pre-commit   | [linter](linter/)                   | arregla y reporta    | Ruff, Pyright strict, Prettier |
| 2 Tests          | a mano       | [addon mutation-testing](../addon/) | falla bajo el mínimo | mutation score                 |
| 3 Second opinion | pull request | [second-opinion](second-opinion/)   | consejo              | revisión escéptica del diff    |

### Paso 1: Lenguaje (pre-commit)

El [linter](linter/) formatea y lintea los archivos modificados, y revisa los
tipos de Python en modo strict. Es un conjunto de hooks, sin nada que correr a
mano. Uno arregla cada archivo que escribe el agente, así los problemas vuelven
enseguida. El hook de pre-commit formatea lo que está en stage, y frena el
commit solo por lo que no puede arreglar.

### Paso 2: Tests (a mano)

[/addon install mutation-testing](../addon/) agrega mutation testing a un repo.
Cambia el código a propósito y espera que los tests fallen. Un comando, que se
corre a mano, falla cuando el score de un lenguaje queda bajo su mínimo.

### Paso 3: Second opinion (pull request)

Un reviewer de IA lee el pull request y lo comenta: diseños más simples,
comportamiento que el cambio puede romper, tests que pasarían con basura.
Ejemplos son PR Agent, que [/addon install pr-agent](../addon/) agrega a un
repo, y CodeRabbit. `/second-opinion` hace el mismo tipo de revisión sobre los
cambios sin commitear. Lista los archivos primero, y los archivos secretos nunca
se envían.
