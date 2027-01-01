import { FieldError, Label, Text, TextArea, TextField } from "react-aria-components";

type Props = {
  label: string;
  hint: string;
  name: string;
  value: string;
  onChange: (text: string) => void;
  minLength: number;
  maxLength: number;
};

/** A field for several paragraphs. */
export function LongText({ label, hint, ...props }: Props) {
  return (
    <TextField {...props} className="field" isRequired>
      <Label>{label}</Label>
      <Text slot="description" className="hint">
        {hint}
      </Text>
      <TextArea rows={14} />
      <FieldError className="field-error" />
    </TextField>
  );
}
