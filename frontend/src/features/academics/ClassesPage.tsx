import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, type Board, type SchoolClass, send } from "../../api/client";
import { useAction, useAnnounce, useErrorText } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  ChangedNotice,
  CheckField,
  Dialog,
  EmptyState,
  Form,
  LinkButton,
  Notice,
  Page,
  Section,
  SelectField,
  Status,
  TextField,
} from "../../components";
import { useSchools } from "../schools/useSchools";
import { ACADEMICS, listed, Loaded, useAcademic, useBoards, useClasses, useClassName, useSeenVersion } from "./data";

const useSuggestions = () => useAcademic(["suggestions"], () => send(api.GET("/academic-suggestions")));

type Open =
  | { kind: "board"; board?: Board }
  | { kind: "add" }
  | { kind: "class"; item: SchoolClass }
  | null;

export function ClassesPage() {
  const { t } = useTranslation();
  const { id: schoolId = "" } = useParams();
  const { can } = usePermissions();
  const boards = useBoards(schoolId);
  const classes = useClasses(schoolId);
  const [open, setOpen] = useState<Open>(null);
  const active = useSchools().data?.find((s) => s.id === schoolId)?.status === "active";
  const manages = active && can("academic.manage", schoolId);
  const close = () => setOpen(null);
  return (
    <Loaded query={boards}>
      {(boardList) => (
        <Page
          title={t("academics.classes")}
          actions={<LinkButton to={`/academics?school=${schoolId}`}>{t("academics.back")}</LinkButton>}
        >
          <Section title={t("academics.boards")}>
            {boardList.length ? (
              <ul className="plain">
                {boardList.map((board) => (
                  <li key={board.id}>
                    <span>{board.name}</span>
                    {manages && (
                      <Button
                        aria-label={t("academics.editNamed", { name: board.name })}
                        onPress={() => setOpen({ kind: "board", board })}
                      >
                        {t("common.edit")}
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState>{t("academics.noBoards")}</EmptyState>
            )}
            {manages && (
              <div>
                <Button kind={boardList.length ? "secondary" : "primary"} onPress={() => setOpen({ kind: "board" })}>
                  {t("academics.addBoard")}
                </Button>
              </div>
            )}
          </Section>
          <Section title={t("academics.classes")}>
            <Loaded query={classes}>
              {(list) => (
                <ClassList
                  schoolId={schoolId}
                  classes={list}
                  manages={!!manages}
                  onEdit={(item) => setOpen({ kind: "class", item })}
                />
              )}
            </Loaded>
            {manages && boardList.length > 0 && (
              <div>
                <Button kind="primary" onPress={() => setOpen({ kind: "add" })}>
                  {t("academics.addClasses")}
                </Button>
              </div>
            )}
          </Section>
          {open?.kind === "board" && (
            <BoardDialog
              schoolId={schoolId}
              board={boardList.find((b) => b.id === open.board?.id)}
              taken={boardList}
              onClose={close}
            />
          )}
          {open?.kind === "add" && (
            <AddClasses schoolId={schoolId} boards={boardList} classes={classes.data ?? []} onClose={close} />
          )}
          {open?.kind === "class" && (
            <ClassDialog
              item={classes.data?.find((c) => c.id === open.item.id) ?? open.item}
              boards={boardList}
              onClose={close}
            />
          )}
        </Page>
      )}
    </Loaded>
  );
}

type ListProps = {
  schoolId: string;
  classes: SchoolClass[];
  manages: boolean;
  onEdit: (item: SchoolClass) => void;
};

function ClassList({ schoolId, classes, manages, onEdit }: ListProps) {
  const { t } = useTranslation();
  const announce = useAnnounce();
  const errorText = useErrorText();
  const nameOf = useClassName(classes);
  const order = useAction(
    async (item: SchoolClass, step: -1 | 1) => {
      const from = classes.indexOf(item);
      const to = Math.min(Math.max(from + step, 0), classes.length - 1);
      if (to !== from) {
        const class_ids = classes.map((c) => c.id);
        class_ids.splice(to, 0, ...class_ids.splice(from, 1));
        const params = { path: { school_id: schoolId } };
        await send(api.PUT("/schools/{school_id}/classes/order", { params, body: { class_ids } }));
      }
      announce(t("academics.moved", { name: nameOf(item), number: to + 1, count: classes.length }));
    },
    { refresh: [ACADEMICS] },
  );
  if (!classes.length) return <EmptyState>{t("academics.noClasses")}</EmptyState>;
  return (
    <>
      {order.error && <Notice kind="error">{errorText(order.error)}</Notice>}
      <ol className="plain">
        {classes.map((item) => (
          <li key={item.id}>
            <span>
              {nameOf(item)} {item.status === "inactive" && <Status value="inactive" />}
            </span>
            {manages && (
              <span className="actions">
                <Button kind="quiet" aria-label={t("academics.upNamed", { name: nameOf(item) })} onPress={() => void order.run(item, -1)}>
                  {t("academics.up")}
                </Button>
                <Button kind="quiet" aria-label={t("academics.downNamed", { name: nameOf(item) })} onPress={() => void order.run(item, 1)}>
                  {t("academics.down")}
                </Button>
                <Button aria-label={t("academics.editNamed", { name: nameOf(item) })} onPress={() => onEdit(item)}>
                  {t("common.edit")}
                </Button>
              </span>
            )}
          </li>
        ))}
      </ol>
    </>
  );
}

type BoardProps = { schoolId: string; board?: Board; taken: Board[]; onClose: () => void };

function BoardDialog({ schoolId, board, taken, onClose }: BoardProps) {
  const { t } = useTranslation();
  const [choice, setChoice] = useState("");
  const suggested = (useSuggestions().data?.boards ?? []).filter((s) => !taken.some((b) => b.name === s.name));
  const options = { refresh: [ACADEMICS], success: t("academics.boardSaved"), onDone: onClose };
  const save = useAction(async (v: Record<string, string>, version: number) => {
    if (board) {
      const params = { path: { board_id: board.id } };
      await send(api.PATCH("/boards/{board_id}", { params, body: { version, name: v.name ?? "" } }));
      return;
    }
    const picked = suggested.find((s) => s.key === choice);
    const body = picked ? { name: picked.name, board_key: picked.key } : { name: v.name ?? "" };
    await send(api.POST("/schools/{school_id}/boards", { params: { path: { school_id: schoolId } }, body }));
  }, options);
  const remove = useAction(
    () => send(api.DELETE("/boards/{board_id}", { params: { path: { board_id: board?.id ?? "" } } })),
    { ...options, success: t("academics.boardRemoved") },
  );
  const version = useSeenVersion(board?.version ?? 0, save.error);
  return (
    <Dialog title={t(board ? "academics.editBoard" : "academics.addBoard")} onClose={onClose}>
      {board && <ChangedNotice error={save.error} refresh={ACADEMICS} items={[[t("academics.boardName"), board.name]]} />}
      <Form error={save.error ?? remove.error} onSubmit={(v) => void save.run(v, version)}>
        {!board && (
          <SelectField
            label={t("academics.board")}
            hint={t("academics.unofficial")}
            value={choice}
            onChange={(e) => setChoice(e.target.value)}
            options={[
              { value: "", label: t("academics.otherBoard") },
              ...suggested.map((s) => ({ value: s.key, label: s.name })),
            ]}
          />
        )}
        {(board || !choice) && (
          <TextField name="name" label={t("academics.boardName")} defaultValue={board?.name} isRequired maxLength={200} />
        )}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t(board ? "academics.saveBoard" : "academics.addBoard")}
          </Button>
          {board && (
            <Button isPending={remove.pending} onPress={() => void remove.run()}>
              {t("academics.removeBoard")}
            </Button>
          )}
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

type AddProps = { schoolId: string; boards: Board[]; classes: SchoolClass[]; onClose: () => void };

function AddClasses({ schoolId, boards, classes, onClose }: AddProps) {
  const { t } = useTranslation();
  const [board, setBoard] = useState(boards.length === 1 ? (boards[0]?.id ?? "") : "");
  const has = (name: string) => classes.some((c) => c.name === name && c.board_id === board);
  const suggested = (useSuggestions().data?.classes ?? []).filter((name) => !has(name));
  const add = useAction(
    async (v: Record<string, string>) => {
      const names = [...suggested.filter((_, i) => `pick.${i}` in v), ...listed(v.others)];
      const params = { path: { school_id: schoolId } };
      const body = { names, board_id: board || null };
      await send(api.POST("/schools/{school_id}/classes", { params, body }));
    },
    { refresh: [ACADEMICS], success: t("academics.classesAdded"), onDone: onClose },
  );
  return (
    <Dialog title={t("academics.addClasses")} onClose={onClose}>
      <Form error={add.error} onSubmit={(v) => void add.run(v)}>
        {boards.length > 1 && (
          <SelectField
            name="board_id"
            label={t("academics.board")}
            required
            value={board}
            onChange={(e) => setBoard(e.target.value)}
            options={[
              { value: "", label: t("academics.chooseBoard") },
              ...boards.map((b) => ({ value: b.id, label: b.name })),
            ]}
          />
        )}
        {suggested.length > 0 && (
          <fieldset>
            <legend>{t("academics.suggestedClasses")}</legend>
            <p className="hint">{t("academics.unofficial")}</p>
            <div className="choices">
              {suggested.map((name, i) => (
                <CheckField key={name} name={`pick.${i}`} value="yes" label={name} />
              ))}
            </div>
          </fieldset>
        )}
        <TextField name="others" label={t("academics.otherClasses")} hint={t("academics.otherClassesHint")} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={add.pending}>
            {t("academics.addClasses")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function ClassDialog({ item, boards, onClose }: { item: SchoolClass; boards: Board[]; onClose: () => void }) {
  const { t } = useTranslation();
  const params = { path: { class_id: item.id } };
  const options = { refresh: [ACADEMICS], success: t("academics.classSaved"), onDone: onClose };
  const save = useAction(
    async (body: { name?: string; board_id?: string; status?: "active" | "inactive" }, version: number) => {
      await send(api.PATCH("/classes/{class_id}", { params, body: { ...body, version } }));
    },
    options,
  );
  const remove = useAction(() => send(api.DELETE("/classes/{class_id}", { params })), {
    ...options,
    success: t("academics.classDeleted"),
  });
  const version = useSeenVersion(item.version, save.error);
  const other = item.status === "active" ? "inactive" : "active";
  return (
    <Dialog title={t("academics.editClass")} onClose={onClose}>
      <ChangedNotice
        error={save.error}
        refresh={ACADEMICS}
        items={[
          [t("academics.className"), item.name],
          [t("academics.board"), item.board_name],
          [t("users.status"), <Status value={item.status} />],
        ]}
      />
      <Form
        error={save.error ?? remove.error}
        onSubmit={(v) => void save.run({ name: v.name, ...(v.board_id ? { board_id: v.board_id } : {}) }, version)}
      >
        <TextField name="name" label={t("academics.className")} defaultValue={item.name} isRequired maxLength={200} autoFocus />
        {boards.length > 1 && (
          <SelectField
            name="board_id"
            label={t("academics.board")}
            hint={t("academics.boardLockHint")}
            defaultValue={item.board_id}
            options={boards.map((b) => ({ value: b.id, label: b.name }))}
          />
        )}
        <p className="hint">{t("academics.inactiveHint")}</p>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("academics.saveClass")}
          </Button>
          <Button isPending={save.pending} onPress={() => void save.run({ status: other }, version)}>
            {t(other === "inactive" ? "academics.deactivate" : "academics.activate")}
          </Button>
          <Button kind="quiet" isPending={remove.pending} onPress={() => void remove.run()}>
            {t("academics.deleteClass")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
