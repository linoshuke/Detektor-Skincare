export { DialogRoot as Sheet, DialogTrigger as SheetTrigger, DialogClose as SheetClose } from 'reka-ui'

export { default as SheetContent } from './SheetContent.vue'

// Header/footer/title/description memakai primitif Dialog yang sama.
export {
  DialogHeader as SheetHeader,
  DialogFooter as SheetFooter,
  DialogTitle as SheetTitle,
  DialogDescription as SheetDescription,
} from '../dialog'
